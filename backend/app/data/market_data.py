"""Live market data & fundamentals fetcher (Zerodha Kite primary + Yahoo Finance NSE live fallback) with freshness enforcement."""

from __future__ import annotations

import json
import logging
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yfinance as yf

from app.config import CACHE_DIR, get_settings
from app.data.kite_client import kite_service
from app.data.universe import UNIVERSE, StockMeta, infer_cap_category, lookup_stock_meta
from app.models.schemas import DataFreshness

logger = logging.getLogger(__name__)

OHLCV_CACHE_DIR = CACHE_DIR / "ohlcv"
FUND_CACHE_FILE = CACHE_DIR / "fundamentals_cache.json"
OHLCV_CACHE_DIR.mkdir(parents=True, exist_ok=True)
IST = timezone(timedelta(hours=5, minutes=30))


def compute_freshness(
    as_of_ts: float,
    source: str,
    note: str = "",
    latest_bar_date: Optional[pd.Timestamp] = None,
) -> DataFreshness:
    now = time.time()
    age = max(0.0, now - as_of_ts)
    if age <= 300:
        status = "LIVE"
    elif age <= 3600:
        status = "FRESH"
    elif age <= 86400:
        status = "AGING"
    else:
        status = "STALE"

    # Also verify that the latest market candle itself isn't stale (>7 calendar days old = halted/delisted/outdated)
    if latest_bar_date is not None:
        try:
            bar_dt = pd.Timestamp(latest_bar_date)
            if bar_dt.tzinfo is not None:
                bar_dt = bar_dt.tz_convert(None)
            today_ist = pd.Timestamp(datetime.now(IST).date())
            gap_days = (today_ist - bar_dt.normalize()).days
            if gap_days > 7:
                status = "STALE"
                note = f"Latest price bar is from {bar_dt.strftime('%Y-%m-%d')} ({gap_days}d old)."
        except Exception:
            pass

    return DataFreshness(
        as_of_utc=datetime.fromtimestamp(as_of_ts, tz=timezone.utc).isoformat(),
        age_seconds=round(age, 1),
        status=status,
        source=source,
        note=note,
    )


class MarketDataService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._ohlcv_mem: Dict[str, Tuple[float, str, pd.DataFrame]] = {}
        self._fund_mem: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        self._load_disk_fundamentals()

    def _load_disk_fundamentals(self) -> None:
        if FUND_CACHE_FILE.exists():
            try:
                raw = json.loads(FUND_CACHE_FILE.read_text(encoding="utf-8"))
                for sym, entry in raw.items():
                    self._fund_mem[sym] = (float(entry["ts"]), entry["data"])
            except Exception as exc:
                logger.warning("Could not load fundamentals cache: %s", exc)

    def _save_disk_fundamentals(self) -> None:
        try:
            payload = {sym: {"ts": ts, "data": data} for sym, (ts, data) in self._fund_mem.items()}
            FUND_CACHE_FILE.write_text(json.dumps(payload), encoding="utf-8")
        except Exception as exc:
            logger.warning("Could not persist fundamentals cache: %s", exc)

    def _ohlcv_disk_path(self, symbol: str) -> Path:
        safe = symbol.upper().replace("^", "IDX_").replace("=", "_").replace(".", "_")
        return OHLCV_CACHE_DIR / f"{safe}.csv"

    def _read_ohlcv_cache(self, symbol: str, ttl: int) -> Optional[Tuple[float, str, pd.DataFrame]]:
        key = symbol.upper()
        now = time.time()
        if key in self._ohlcv_mem:
            ts, src, df = self._ohlcv_mem[key]
            if now - ts <= ttl and len(df) >= 30:
                return ts, src, df
        path = self._ohlcv_disk_path(key)
        meta_path = path.with_suffix(".meta.json")
        if path.exists() and meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                ts = float(meta["ts"])
                if now - ts <= ttl:
                    df = pd.read_csv(path, index_col=0, parse_dates=True)
                    if len(df) >= 30:
                        src = meta.get("source", "Yahoo Finance NSE")
                        self._ohlcv_mem[key] = (ts, src, df)
                        return ts, src, df
            except Exception:
                pass
        return None

    def _write_ohlcv_cache(self, symbol: str, source: str, df: pd.DataFrame) -> float:
        key = symbol.upper()
        ts = time.time()
        clean_df = df[["Open", "High", "Low", "Close", "Volume"]].dropna().copy()
        if clean_df.index.tz is not None:
            clean_df.index = clean_df.index.tz_localize(None)
        self._ohlcv_mem[key] = (ts, source, clean_df)
        try:
            path = self._ohlcv_disk_path(key)
            clean_df.to_csv(path)
            path.with_suffix(".meta.json").write_text(
                json.dumps({"ts": ts, "source": source}), encoding="utf-8"
            )
        except Exception:
            pass
        return ts

    def fetch_batch_ohlcv(
        self, symbols: List[str], force_refresh: bool = False, period: str = "18mo"
    ) -> Dict[str, Tuple[float, str, pd.DataFrame]]:
        """Batch fetch daily OHLCV for NSE equities (or index tickers) cleanly and quickly."""
        ttl = 0 if force_refresh else self.settings.quote_cache_ttl_seconds
        results: Dict[str, Tuple[float, str, pd.DataFrame]] = {}
        missing: List[str] = []

        for sym in symbols:
            cached = None if force_refresh else self._read_ohlcv_cache(sym, ttl)
            if cached is not None:
                results[sym.upper()] = cached
            else:
                missing.append(sym.upper())

        if not missing:
            return results

        # Map NSE symbols to yfinance ticker format (keep ^indices and =X forex intact)
        yf_map: Dict[str, str] = {}
        for sym in missing:
            if sym.startswith("^") or "=" in sym or "." in sym:
                yf_map[sym] = sym
            else:
                yf_map[sym] = f"{sym}.NS"

        # 1. Try Kite live quotes overlay for NSE equities if Kite is connected
        nse_missing = [s for s in missing if not (s.startswith("^") or "=" in s or "." in s)]
        kite_quotes = kite_service.get_live_quotes(nse_missing) if kite_service.is_connected else {}

        # 2. Download historical candles via yfinance in chunks of 35 for reliability & speed
        chunk_size = 35
        yf_tickers = list(yf_map.values())
        reverse_map = {v: k for k, v in yf_map.items()}

        for i in range(0, len(yf_tickers), chunk_size):
            chunk = yf_tickers[i : i + chunk_size]
            try:
                raw = yf.download(
                    tickers=" ".join(chunk),
                    period=period,
                    interval="1d",
                    group_by="ticker" if len(chunk) > 1 else "column",
                    auto_adjust=True,
                    progress=False,
                    threads=True,
                )
                if raw is None or raw.empty:
                    continue

                if len(chunk) == 1:
                    t = chunk[0]
                    orig = reverse_map[t]
                    sub = raw.copy()
                    if isinstance(sub.columns, pd.MultiIndex):
                        sub.columns = [c[0] for c in sub.columns]
                    if set(["Open", "High", "Low", "Close", "Volume"]).issubset(sub.columns):
                        sub = sub[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
                        if len(sub) >= 20:
                            sub, src = self._overlay_kite_ltp(orig, sub, kite_quotes)
                            ts = self._write_ohlcv_cache(orig, src, sub)
                            results[orig] = (ts, src, sub)
                else:
                    top_cols = set(raw.columns.get_level_values(0))
                    for t in chunk:
                        if t not in top_cols:
                            continue
                        orig = reverse_map[t]
                        sub = raw[t].copy()
                        if set(["Open", "High", "Low", "Close", "Volume"]).issubset(sub.columns):
                            sub = sub[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
                            if len(sub) >= 20:
                                sub, src = self._overlay_kite_ltp(orig, sub, kite_quotes)
                                ts = self._write_ohlcv_cache(orig, src, sub)
                                results[orig] = (ts, src, sub)
            except Exception as exc:
                logger.warning("yfinance batch download error for chunk %d: %s", i, exc)

        return results

    def _overlay_kite_ltp(
        self, symbol: str, df: pd.DataFrame, kite_quotes: Dict[str, Dict[str, Any]]
    ) -> Tuple[pd.DataFrame, str]:
        """Safely overlay live Kite intraday OHLC/LTP without tz errors or fake weekend/holiday candles."""
        clean = df.copy()
        if isinstance(clean.index, pd.DatetimeIndex) and clean.index.tz is not None:
            clean.index = clean.index.tz_convert(None)

        q = kite_quotes.get(symbol.upper())
        if not q or q.get("ltp", 0) <= 0 or clean.empty:
            return clean, "Yahoo Finance NSE Live"

        ltp = float(q["ltp"])
        last_idx = pd.Timestamp(clean.index[-1]).normalize()
        trade_dt: Optional[pd.Timestamp] = None
        raw_ts = q.get("timestamp")
        if raw_ts:
            try:
                parsed = pd.Timestamp(raw_ts)
                if parsed.tzinfo is not None:
                    parsed = parsed.tz_convert(IST).tz_localize(None)
                trade_dt = parsed.normalize()
            except Exception:
                trade_dt = None

        if trade_dt is None:
            now_ist = datetime.now(IST)
            # Do not fabricate a new candle on weekends
            if now_ist.weekday() >= 5:
                trade_dt = last_idx
            else:
                trade_dt = pd.Timestamp(now_ist.date())

        q_open = float(q.get("open") or ltp)
        q_high = float(q.get("high") or ltp)
        q_low = float(q.get("low") or ltp)
        q_vol = float(q.get("volume") or clean["Volume"].tail(5).mean())

        if trade_dt <= last_idx:
            clean.iloc[-1, clean.columns.get_loc("Close")] = ltp
            clean.iloc[-1, clean.columns.get_loc("High")] = max(float(clean.iloc[-1]["High"]), q_high, ltp)
            clean.iloc[-1, clean.columns.get_loc("Low")] = min(float(clean.iloc[-1]["Low"]), q_low, ltp)
        else:
            new_row = pd.DataFrame(
                {
                    "Open": [q_open],
                    "High": [max(q_open, q_high, ltp)],
                    "Low": [min(q_open, q_low, ltp)],
                    "Close": [ltp],
                    "Volume": [q_vol],
                },
                index=[trade_dt],
            )
            clean = pd.concat([clean, new_row])
        return clean, "Zerodha Kite Live + NSE Historical"

    def fetch_single_ohlcv(
        self, symbol: str, force_refresh: bool = False, period: str = "18mo"
    ) -> Optional[Tuple[float, str, pd.DataFrame]]:
        sym = symbol.upper().replace(".NS", "").strip()
        # Try Kite historical first if connected & force_refresh or single stock deep-dive
        if kite_service.is_connected and not (sym.startswith("^") or "=" in sym):
            cached = None if force_refresh else self._read_ohlcv_cache(sym, self.settings.quote_cache_ttl_seconds)
            if cached is not None:
                return cached
            kite_df = kite_service.get_historical_ohlcv(sym, days=450)
            if kite_df is not None and len(kite_df) >= 60:
                kite_quotes = kite_service.get_live_quotes([sym])
                kite_df, src = self._overlay_kite_ltp(sym, kite_df, kite_quotes)
                ts = self._write_ohlcv_cache(sym, src, kite_df)
                return ts, src, kite_df

        batch = self.fetch_batch_ohlcv([sym], force_refresh=force_refresh, period=period)
        return batch.get(sym)

    def _fetch_one_fundamental(self, symbol: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        yf_sym = symbol if ("." in symbol or symbol.startswith("^")) else f"{symbol}.NS"
        try:
            tk = yf.Ticker(yf_sym)
            info = tk.info or {}
            if not info or (not info.get("marketCap") and not info.get("currentPrice") and not info.get("regularMarketPrice")):
                return symbol, None

            mcap = info.get("marketCap")
            mcap_cr = round(float(mcap) / 1e7, 2) if mcap else None
            fcf = info.get("freeCashflow")
            fcf_cr = round(float(fcf) / 1e7, 2) if fcf else None

            def _pct(val: Any) -> Optional[float]:
                if val is None:
                    return None
                try:
                    v = float(val)
                except (TypeError, ValueError):
                    return None
                if not math.isfinite(v):
                    return None
                # yfinance ratios (ROE, ROA, margins, growth) are decimal fractions (e.g. 0.185 = 18.5%)
                return round(v * 100.0, 2)

            def _num(val: Any) -> Optional[float]:
                if val is None:
                    return None
                try:
                    v = float(val)
                except (TypeError, ValueError):
                    return None
                if not math.isfinite(v):
                    return None
                return round(v, 2)

            de = _num(info.get("debtToEquity"))
            # yfinance consistently reports debtToEquity as a percentage (e.g. 3.5 => 3.5% => 0.035x)
            de_ratio = round(de / 100.0, 2) if de is not None else None

            div_yield = _num(info.get("dividendYield"))
            # yfinance >= 0.2.54 reports dividendYield already in % (e.g. 1.45 = 1.45%, 0.15 = 0.15%)
            div_yield_pct = div_yield if (div_yield is not None and div_yield >= 0) else None

            meta = lookup_stock_meta(symbol)
            return symbol, {
                "name": info.get("longName") or info.get("shortName") or meta.name,
                "sector_yf": info.get("sector"),
                "industry_yf": info.get("industry"),
                "market_cap_cr": mcap_cr,
                "cap_category": infer_cap_category(mcap_cr, fallback=meta.cap_category),
                "pe_ratio": _num(info.get("trailingPE")),
                "forward_pe": _num(info.get("forwardPE")),
                "pb_ratio": _num(info.get("priceToBook")),
                "roe_pct": _pct(info.get("returnOnEquity")),
                "roa_pct": _pct(info.get("returnOnAssets")),
                "debt_to_equity": de_ratio,
                "revenue_growth_pct": _pct(info.get("revenueGrowth")),
                "earnings_growth_pct": _pct(info.get("earningsGrowth") or info.get("earningsQuarterlyGrowth")),
                "operating_margin_pct": _pct(info.get("operatingMargins")),
                "dividend_yield_pct": div_yield_pct,
                "free_cash_flow_cr": fcf_cr,
                "promoter_or_insider_pct": _pct(info.get("heldPercentInsiders")),
                "beta": _num(info.get("beta")),
                "target_mean_analyst": _num(info.get("targetMeanPrice")),
                "analyst_count": info.get("numberOfAnalystOpinions"),
            }
        except Exception as exc:
            logger.debug("Fundamentals fetch failed for %s: %s", symbol, exc)
            return symbol, None

    def fetch_fundamentals(
        self, symbols: List[str], force_refresh: bool = False
    ) -> Dict[str, Tuple[float, Dict[str, Any]]]:
        now = time.time()
        ttl = 0 if force_refresh else self.settings.fundamentals_cache_ttl_seconds
        results: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        missing: List[str] = []

        for sym in symbols:
            key = sym.upper().replace(".NS", "")
            if not force_refresh and key in self._fund_mem:
                ts, data = self._fund_mem[key]
                if now - ts <= ttl:
                    results[key] = (ts, data)
                    continue
            missing.append(key)

        if missing:
            updated = False
            with ThreadPoolExecutor(max_workers=12) as pool:
                futures = {pool.submit(self._fetch_one_fundamental, sym): sym for sym in missing}
                for fut in as_completed(futures):
                    sym, data = fut.result()
                    if data is not None:
                        ts = time.time()
                        self._fund_mem[sym] = (ts, data)
                        results[sym] = (ts, data)
                        updated = True
                    elif sym in self._fund_mem:
                        # Use last known if live fetch transiently failed
                        results[sym] = self._fund_mem[sym]
            if updated:
                self._save_disk_fundamentals()

        return results


market_data_service = MarketDataService()
