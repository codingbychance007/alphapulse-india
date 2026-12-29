"""Live Indian macro indicators, sector rotation trends, and live news + financial sentiment engine."""

from __future__ import annotations

import logging
import re
import time
import urllib.parse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List, Optional, Tuple

import feedparser
import httpx
import pandas as pd

from app.config import get_settings
from app.data.market_data import compute_freshness, market_data_service
from app.data.universe import MAJOR_INDUSTRIES, UNIVERSE
from app.models.schemas import DataFreshness, MacroIndicator, MacroSnapshot, NewsItem, SectorTrend

logger = logging.getLogger(__name__)

MACRO_TICKERS = [
    ("^NSEI", "NIFTY 50", "Core Indian large-cap equity benchmark."),
    ("^NSEBANK", "BANK NIFTY", "Banking & credit cycle pulse."),
    ("^INDIAVIX", "India VIX", "Implied 30-day volatility gauge (lower = calmer risk appetite)."),
    ("INR=X", "USD / INR", "Rupee depreciation aids IT/Pharma exporters; hurts oil importers."),
    ("BZ=F", "Brent Crude ($)", "Lower crude reduces India's import bill & boosts margins."),
    ("^TNX", "US 10Y Yield (%)", "Global risk-free rate driving FII equity flows into India."),
]

POSITIVE_WORDS = {
    "beat", "beats", "surge", "surges", "rally", "rallies", "jump", "jumps", "gain", "gains",
    "upgrade", "upgraded", "outperform", "buy", "strong", "record", "profit", "growth", "expansion",
    "order", "wins", "won", "contract", "approval", "approved", "buyback", "dividend", "bullish",
    "soars", "breakout", "margin", "upside", "momentum", "robust", "launch", "partnership", "deal",
    "boost", "boosts", "highest", "recovery", "rebound", "raises", "raised", "positive",
}

NEGATIVE_WORDS = {
    "miss", "misses", "fall", "falls", "drop", "drops", "plunge", "plunges", "slump", "slumps",
    "downgrade", "downgraded", "underperform", "sell", "weak", "loss", "losses", "decline", "cut",
    "cuts", "probe", "penalty", "fine", "sebi", "notice", "lawsuit", "fraud", "default", "debt",
    "bearish", "warning", "slowdown", "layoff", "resigns", "resignation", "delay", "delays",
    "headwind", "pressure", "crash", "tumbles", "investigation", "recall", "margin pressure", "risk",
}

CATALYST_PATTERNS = [
    ("Earnings / Results", r"\b(q[1-4]|quarter|earnings|results|profit|revenue|ebitda|pat)\b"),
    ("Order / Contract Win", r"\b(order|contract|deal|tender|bagged|wins|partnership|mou)\b"),
    ("Regulatory / Policy", r"\b(rbi|sebi|fda|usfda|ministry|policy|tariff|gst|budget|approval)\b"),
    ("Analyst Rating", r"\b(target|brokerage|upgrade|downgrade|buy|sell|motilal|jefferies|clsa|goldman|morgan)\b"),
    ("Corporate Action", r"\b(dividend|buyback|split|bonus|merger|acquisition|demerger|ipo|capex)\b"),
]


def score_headline_sentiment(title: str) -> Tuple[float, str, Optional[str]]:
    lower = title.lower()
    tokens = set(re.findall(r"[a-z0-9]+", lower))
    pos = len(tokens.intersection(POSITIVE_WORDS))
    neg = len(tokens.intersection(NEGATIVE_WORDS))
    if "margin pressure" in lower or "profit falls" in lower or "net loss" in lower:
        neg += 2
    if "profit rises" in lower or "profit jumps" in lower or "beats estimates" in lower:
        pos += 2

    if pos == 0 and neg == 0:
        score = 0.0
    else:
        score = max(-1.0, min(1.0, (pos - neg) / max(2.0, pos + neg)))

    label = "Positive" if score >= 0.18 else ("Negative" if score <= -0.18 else "Neutral")

    catalyst = None
    for tag, pat in CATALYST_PATTERNS:
        if re.search(pat, lower):
            catalyst = tag
            break
    return round(score, 2), label, catalyst


class MacroNewsService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._macro_cache: Optional[Tuple[float, MacroSnapshot]] = None
        self._news_cache: Dict[str, Tuple[float, List[NewsItem]]] = {}

    def get_macro_snapshot(
        self,
        universe_ohlcv: Optional[Dict[str, Tuple[float, str, pd.DataFrame]]] = None,
        force_refresh: bool = False,
    ) -> MacroSnapshot:
        now = time.time()
        if (
            not force_refresh
            and self._macro_cache is not None
            and now - self._macro_cache[0] <= self.settings.macro_cache_ttl_seconds
            and universe_ohlcv is None
        ):
            cached_ts, cached_snap = self._macro_cache
            # Recompute freshness dynamically so age_seconds & status never freeze!
            return cached_snap.model_copy(
                update={"freshness": compute_freshness(cached_ts, cached_snap.freshness.source)}
            )

        macro_syms = [m[0] for m in MACRO_TICKERS]
        fetched = market_data_service.fetch_batch_ohlcv(macro_syms, force_refresh=force_refresh, period="6mo")

        indicators: List[MacroIndicator] = []
        nifty_1m = 0.0
        nifty_3m = 0.0
        vix_val = 15.0
        crude_change = 0.0
        oldest_ts = now

        for sym, name, note in MACRO_TICKERS:
            entry = fetched.get(sym.upper())
            if entry is None:
                indicators.append(MacroIndicator(symbol=sym, name=name, trend="Neutral", impact_note=note))
                continue
            ts, _src, df = entry
            oldest_ts = min(oldest_ts, ts)
            closes = df["Close"].dropna()
            if len(closes) < 2:
                continue
            val = float(closes.iloc[-1])
            prev = float(closes.iloc[-2])
            chg = ((val - prev) / prev) * 100.0 if prev > 0 else 0.0
            base_1m = float(closes.iloc[-min(22, len(closes))])
            base_3m = float(closes.iloc[-min(64, len(closes))])
            ret_1m = ((val - base_1m) / base_1m) * 100.0 if base_1m > 0 else 0.0
            ret_3m = ((val - base_3m) / base_3m) * 100.0 if base_3m > 0 else 0.0

            if sym == "^NSEI":
                nifty_1m, nifty_3m = ret_1m, ret_3m
                trend = "Bullish" if ret_1m > 1.0 and ret_3m > 0 else ("Bearish" if ret_1m < -2.0 else "Neutral")
            elif sym == "^INDIAVIX":
                vix_val = val
                trend = "Elevated" if val > 18 else ("Bullish" if val < 13.5 else "Neutral")
            elif sym in ("BZ=F", "^TNX", "INR=X"):
                if sym == "BZ=F":
                    crude_change = ret_1m
                trend = "Bearish" if ret_1m > 4.0 else ("Bullish" if ret_1m < -3.0 else "Neutral")
            else:
                trend = "Bullish" if ret_1m > 1.0 else ("Bearish" if ret_1m < -2.0 else "Neutral")

            indicators.append(
                MacroIndicator(
                    symbol=sym,
                    name=name,
                    value=round(val, 2),
                    change_pct=round(chg, 2),
                    trend=trend,
                    impact_note=note,
                )
            )

        # Compute real sector rotation trends from constituent stock OHLCV
        if universe_ohlcv is None:
            universe_ohlcv = market_data_service.fetch_batch_ohlcv(
                [s.symbol for s in UNIVERSE], force_refresh=False, period="18mo"
            )

        sector_trends: List[SectorTrend] = []
        for industry in MAJOR_INDUSTRIES:
            members = [s.symbol for s in UNIVERSE if s.industry == industry]
            r1m_list, r3m_list, above_50dma = [], [], 0
            valid_count = 0
            for sym in members:
                entry = universe_ohlcv.get(sym)
                if not entry:
                    continue
                closes = entry[2]["Close"].dropna()
                if len(closes) < 65:
                    continue
                valid_count += 1
                last = float(closes.iloc[-1])
                c1m = float(closes.iloc[-22])
                c3m = float(closes.iloc[-64])
                if c1m <= 0 or c3m <= 0:
                    continue
                r1m_list.append(((last - c1m) / c1m) * 100.0)
                r3m_list.append(((last - c3m) / c3m) * 100.0)
                dma50 = float(closes.tail(50).mean())
                if last >= dma50:
                    above_50dma += 1

            avg_1m = round(sum(r1m_list) / len(r1m_list), 2) if r1m_list else 0.0
            avg_3m = round(sum(r3m_list) / len(r3m_list), 2) if r3m_list else 0.0
            rs = round(avg_3m - nifty_3m, 2)
            breadth = round((above_50dma / valid_count) * 100.0, 1) if valid_count else 50.0

            if rs >= 2.0 and avg_1m >= 0:
                regime = "Leading"
            elif rs < 2.0 and avg_1m > nifty_1m:
                regime = "Improving"
            elif rs >= 0 and avg_1m < 0:
                regime = "Weakening"
            else:
                regime = "Lagging"

            sector_trends.append(
                SectorTrend(
                    industry=industry,
                    return_1m_pct=avg_1m,
                    return_3m_pct=avg_3m,
                    relative_strength_vs_nifty=rs,
                    regime=regime,
                    breadth_pct=breadth,
                )
            )

        sector_trends.sort(key=lambda x: x.relative_strength_vs_nifty, reverse=True)

        if nifty_3m > 3 and vix_val < 17:
            market_regime = "Risk-On Uptrend"
        elif nifty_3m < -3 or vix_val > 20:
            market_regime = "Defensive / High Volatility"
        else:
            market_regime = "Selective / Stock-Picker's Market"

        leaders = ", ".join(s.industry for s in sector_trends[:2]) if sector_trends else "Large Caps"
        laggards = ", ".join(s.industry for s in sector_trends[-2:]) if len(sector_trends) >= 2 else "None"
        macro_summary = (
            f"NIFTY 50 1M/3M: {nifty_1m:+.1f}% / {nifty_3m:+.1f}% | India VIX at {vix_val:.1f} ({market_regime}). "
            f"Leading sectors: {leaders}. Lagging: {laggards}. "
            f"Brent Crude 1M move: {crude_change:+.1f}%."
        )

        snap = MacroSnapshot(
            indicators=indicators,
            sector_trends=sector_trends,
            market_regime=market_regime,
            macro_summary=macro_summary,
            freshness=compute_freshness(oldest_ts, "Yahoo Finance Global & NSE Indices"),
        )
        self._macro_cache = (now, snap)
        return snap

    def fetch_stock_news(
        self, symbol: str, company_name: str, limit: int = 8, force_refresh: bool = False
    ) -> List[NewsItem]:
        key = symbol.upper()
        now = time.time()
        if not force_refresh and key in self._news_cache:
            ts, cached_items = self._news_cache[key]
            if now - ts <= self.settings.news_cache_ttl_seconds:
                return cached_items[:limit]

        items: List[NewsItem] = []
        clean_name = re.sub(r"\b(Ltd|Limited|India|Corp|Industries)\b", "", company_name, flags=re.I).strip()
        query = f"{clean_name} OR {key} NSE stock India"
        rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"

        try:
            with httpx.Client(timeout=8.0, follow_redirects=True) as client:
                resp = client.get(rss_url, headers={"User-Agent": "Mozilla/5.0"})
                if resp.status_code == 200:
                    parsed = feedparser.parse(resp.text)
                    for entry in parsed.entries[: limit + 4]:
                        raw_title = str(entry.get("title") or "").strip()
                        if not raw_title:
                            continue
                        # Google News titles often end with " - Publisher"
                        source = "Indian Markets News"
                        title = raw_title
                        if " - " in raw_title:
                            parts = raw_title.rsplit(" - ", 1)
                            title, source = parts[0].strip(), parts[1].strip()
                        pub_raw = entry.get("published") or ""
                        try:
                            pub_iso = parsedate_to_datetime(pub_raw).astimezone(timezone.utc).isoformat()
                        except Exception:
                            pub_iso = datetime.now(timezone.utc).isoformat()

                        score, label, catalyst = score_headline_sentiment(title)
                        items.append(
                            NewsItem(
                                title=title,
                                source=source,
                                published_at=pub_iso,
                                url=str(entry.get("link") or ""),
                                sentiment_score=score,
                                sentiment_label=label,
                                catalyst_tag=catalyst,
                            )
                        )
        except Exception as exc:
            logger.debug("Google News RSS fetch failed for %s: %s", key, exc)

        # Deduplicate & sort newest first
        seen = set()
        deduped: List[NewsItem] = []
        for it in sorted(items, key=lambda x: x.published_at, reverse=True):
            norm = it.title.lower()[:65]
            if norm not in seen:
                seen.add(norm)
                deduped.append(it)
            if len(deduped) >= limit:
                break

        self._news_cache[key] = (now, deduped)
        return deduped


macro_news_service = MacroNewsService()
