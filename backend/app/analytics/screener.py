"""Composite stock screening, target/stop-loss calibration, confidence scoring & Top-10 ranking engine."""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

from app.analytics.forecasting import run_time_series_forecast
from app.analytics.fundamentals import analyze_fundamentals
from app.analytics.technicals import analyze_technicals
from app.data.macro_news import macro_news_service
from app.data.market_data import compute_freshness, market_data_service
from app.data.universe import MAJOR_INDUSTRIES, UNIVERSE, StockMeta, infer_cap_category, lookup_stock_meta
from app.models.schemas import (
    ConfidenceTier,
    FundamentalMetrics,
    MacroSnapshot,
    NewsItem,
    PriceTargets,
    ReasoningPillar,
    ScreenerResponse,
    ScreenerStockCard,
    TechnicalMetrics,
    TimeSeriesForecast,
)


def compute_price_targets(
    ltp: float,
    fundamentals: FundamentalMetrics,
    technicals: TechnicalMetrics,
    forecast: TimeSeriesForecast,
    analyst_target: Optional[float] = None,
    horizon_months: int = 9,
) -> PriceTargets:
    """Calibrate 6-12M positional target price range, stop-loss range & confidence score."""
    # Combine statistical forecast with fundamental valuation bias and analyst consensus (if available)
    val_bias = 0.0
    if fundamentals.valuation_label == "Attractive":
        val_bias = 0.08
    elif fundamentals.valuation_label == "Reasonable":
        val_bias = 0.04
    elif fundamentals.valuation_label == "Expensive":
        val_bias = -0.04
    elif fundamentals.valuation_label == "Stretched":
        val_bias = -0.09

    # Base target blends time-series forecast (60%), fundamental growth/valuation implied (25%), analyst mean (15% if present)
    growth_implied = ltp * (1.0 + np.clip(((fundamentals.fundamental_score - 50.0) / 100.0) * 0.35 + val_bias, -0.15, 0.30))
    if analyst_target and analyst_target > ltp * 0.5 and analyst_target < ltp * 2.2:
        base_raw = 0.55 * forecast.blended_target_price + 0.25 * growth_implied + 0.20 * analyst_target
    else:
        base_raw = 0.65 * forecast.blended_target_price + 0.35 * growth_implied

    # Ensure sensible spread between Target Low, Base, High using forecast uncertainty & ATR
    atr_pct = (technicals.atr_pct or 2.0) / 100.0
    band_half = float(np.clip(atr_pct * 3.2, 0.045, 0.14))

    target_base = round(float(max(ltp * 0.78, min(ltp * 1.65, base_raw))), 2)
    target_low = round(float(max(ltp * 0.72, target_base * (1.0 - band_half))), 2)
    # For bullish base targets (+5%+), keep target_low above LTP so buyers never see a target starting below today's price
    if target_base >= ltp * 1.05 and target_low < ltp * 1.015:
        target_low = round(min(target_base * 0.985, ltp * 1.015), 2)
    target_high = round(float(min(ltp * 1.85, target_base * (1.0 + band_half * 1.15))), 2)
    if target_low > target_base:
        target_low = round(target_base * 0.95, 2)
    if target_high < target_base:
        target_high = round(target_base * 1.05, 2)

    # Stop-loss range calibrated to ATR & structural support (50/200 DMA) for 6-12M positional trades
    atr = technicals.atr_14 or (ltp * 0.022)
    sl_tight_raw = ltp - 2.4 * atr
    # Constrain tight stop to 5%–11% below LTP
    sl_tight = round(float(np.clip(sl_tight_raw, ltp * 0.89, ltp * 0.95)), 2)

    # Structural stop anchors near 200DMA (with 3% buffer) or 3.8*ATR, constrained to 9%–18% below LTP
    dma_anchor = (technicals.dma_200 * 0.97) if (technicals.dma_200 and technicals.dma_200 < ltp * 0.96) else (ltp - 3.8 * atr)
    sl_struct = round(float(np.clip(min(dma_anchor, sl_tight * 0.95), ltp * 0.82, ltp * 0.91)), 2)

    # Risk-reward based on mid stop-loss to base target
    mid_sl = (sl_tight + sl_struct) / 2.0
    risk_abs = max(ltp - mid_sl, ltp * 0.03)
    reward_abs = max(target_base - ltp, 0.0)
    rr_ratio = round(reward_abs / risk_abs, 2)
    sl_risk_pct = round(((ltp - mid_sl) / ltp) * 100.0, 2)

    # Confidence calibration (0-100): model agreement + walk-forward accuracy + pillar alignment
    pillar_std = float(
        np.std([fundamentals.fundamental_score, technicals.technical_score, forecast.forecast_score])
    )
    alignment_score = float(np.clip(100.0 - pillar_std * 1.8, 35.0, 95.0))
    mape_score = float(np.clip(100.0 - forecast.backtest_mape_pct * 2.6, 30.0, 95.0))
    data_completeness = 90.0 if (fundamentals.pe_ratio is not None and fundamentals.roe_pct is not None) else 72.0

    conf = round(
        float(
            np.clip(
                0.32 * forecast.model_agreement_score
                + 0.28 * mape_score
                + 0.25 * alignment_score
                + 0.15 * data_completeness,
                32.0,
                93.0,
            )
        ),
        1,
    )
    tier: ConfidenceTier = "High" if conf >= 74 else ("Medium" if conf >= 58 else "Low")

    return PriceTargets(
        horizon_label=f"{max(3, horizon_months - 3)}–{horizon_months + 3} Months",
        target_low=target_low,
        target_base=target_base,
        target_high=target_high,
        expected_upside_low_pct=round(((target_low - ltp) / ltp) * 100.0, 2),
        expected_upside_base_pct=round(((target_base - ltp) / ltp) * 100.0, 2),
        expected_upside_high_pct=round(((target_high - ltp) / ltp) * 100.0, 2),
        stop_loss_tight=sl_tight,
        stop_loss_structural=sl_struct,
        stop_loss_risk_pct=sl_risk_pct,
        risk_reward_ratio=rr_ratio,
        confidence_score=conf,
        confidence_tier=tier,
    )


def derive_action(composite_score: float, targets: PriceTargets) -> str:
    if composite_score >= 73 and targets.expected_upside_base_pct >= 12 and targets.risk_reward_ratio >= 1.5:
        return "STRONG BUY"
    if composite_score >= 62 and targets.expected_upside_base_pct >= 6:
        return "BUY"
    if composite_score >= 47:
        return "HOLD"
    if composite_score >= 36:
        return "TRIM"
    return "SELL"


def compute_macro_micro_score(
    industry: str, macro: MacroSnapshot, technicals: TechnicalMetrics
) -> float:
    sector_map = {s.industry: s for s in macro.sector_trends}
    st = sector_map.get(industry)
    score = 55.0
    if st:
        if st.regime == "Leading":
            score += 22.0
        elif st.regime == "Improving":
            score += 12.0
        elif st.regime == "Weakening":
            score -= 8.0
        else:
            score -= 16.0
        score += float(np.clip(st.relative_strength_vs_nifty * 1.1, -12.0, 12.0))
    if technicals.relative_strength_vs_nifty_3m is not None:
        score += float(np.clip(technicals.relative_strength_vs_nifty_3m * 0.7, -10.0, 12.0))
    return round(float(np.clip(score, 10.0, 98.0)), 1)


def compute_news_score(news: List[NewsItem]) -> Tuple[float, str, str]:
    if not news:
        return 55.0, "Neutral", "No major breaking headlines in recent cycle."
    avg = sum(n.sentiment_score for n in news) / len(news)
    score = round(float(np.clip(55.0 + avg * 42.0, 15.0, 95.0)), 1)
    label = "Positive" if avg >= 0.12 else ("Negative" if avg <= -0.12 else "Neutral")
    return score, label, news[0].title


def evaluate_single_stock(
    symbol: str,
    ohlcv_entry: Tuple[float, str, pd.DataFrame],
    fund_raw: Optional[Dict[str, Any]],
    macro: MacroSnapshot,
    horizon_months: int = 9,
    fetch_news: bool = True,
    include_forecast_series: bool = False,
) -> Dict[str, Any]:
    meta = lookup_stock_meta(symbol)
    ts, src, df = ohlcv_entry
    nifty_ind = next((i for i in macro.indicators if i.symbol == "^NSEI"), None)
    # Approximate Nifty 3M from sector average baseline if needed
    nifty_3m = 0.0
    if macro.sector_trends:
        # rs = sector_3m - nifty_3m => nifty_3m = sector_3m - rs
        s0 = macro.sector_trends[0]
        nifty_3m = s0.return_3m_pct - s0.relative_strength_vs_nifty

    name = (fund_raw or {}).get("name") or meta.name
    cap_cat = (fund_raw or {}).get("cap_category") or infer_cap_category((fund_raw or {}).get("market_cap_cr"), meta.cap_category)
    industry = meta.industry

    fundamentals = analyze_fundamentals(fund_raw, industry)
    technicals = analyze_technicals(df, nifty_3m_return=nifty_3m)
    forecast = run_time_series_forecast(df, horizon_months=horizon_months, include_series=include_forecast_series)
    macro_micro_score = compute_macro_micro_score(industry, macro, technicals)

    news: List[NewsItem] = []
    if fetch_news:
        news = macro_news_service.fetch_stock_news(meta.symbol, name, limit=6)
    news_score, news_label, headline_preview = compute_news_score(news)

    # Balanced 6-12M Positional Weights:
    # Fundamentals 34% | Technicals/Micro 22% | Time-Series Forecast 22% | Macro & Sector 12% | News & Catalysts 10%
    composite = round(
        float(
            np.clip(
                0.34 * fundamentals.fundamental_score
                + 0.22 * technicals.technical_score
                + 0.22 * forecast.forecast_score
                + 0.12 * macro_micro_score
                + 0.10 * news_score,
                5.0,
                98.0,
            )
        ),
        1,
    )

    targets = compute_price_targets(
        ltp=technicals.ltp,
        fundamentals=fundamentals,
        technicals=technicals,
        forecast=forecast,
        analyst_target=(fund_raw or {}).get("target_mean_analyst"),
        horizon_months=horizon_months,
    )
    action = derive_action(composite, targets)
    latest_bar = df.index[-1] if not df.empty else None
    freshness = compute_freshness(ts, src, latest_bar_date=latest_bar)

    # Build crisp one-line thesis
    top_hl = fundamentals.highlights[0] if fundamentals.highlights else f"{fundamentals.valuation_label} valuation"
    one_line = (
        f"{technicals.trend_regime}; {top_hl.rstrip('.')}; "
        f"ETS+ARIMA projects {forecast.expected_return_pct:+.1f}% over {horizon_months}M (R:R {targets.risk_reward_ratio:.1f}x)."
    )

    card = ScreenerStockCard(
        symbol=meta.symbol,
        yf_symbol=meta.yf_symbol,
        name=name,
        industry=industry,
        cap_category=cap_cat,
        ltp=technicals.ltp,
        day_change_pct=technicals.day_change_pct,
        market_cap_cr=fundamentals.market_cap_cr,
        pe_ratio=fundamentals.pe_ratio,
        roe_pct=fundamentals.roe_pct,
        revenue_growth_pct=fundamentals.revenue_growth_pct,
        composite_score=composite,
        fundamental_score=fundamentals.fundamental_score,
        technical_score=technicals.technical_score,
        forecast_score=forecast.forecast_score,
        macro_micro_score=macro_micro_score,
        news_score=news_score,
        action=action,
        target_low=targets.target_low,
        target_high=targets.target_high,
        expected_upside_pct=targets.expected_upside_base_pct,
        stop_loss_low=targets.stop_loss_structural,
        stop_loss_high=targets.stop_loss_tight,
        risk_reward_ratio=targets.risk_reward_ratio,
        confidence_score=targets.confidence_score,
        confidence_tier=targets.confidence_tier,
        forecast_model=forecast.model_used,
        news_sentiment_label=news_label,
        headline_preview=headline_preview,
        one_line_thesis=one_line,
        freshness=freshness,
    )

    return {
        "card": card,
        "fundamentals": fundamentals,
        "technicals": technicals,
        "forecast": forecast,
        "targets": targets,
        "macro_micro_score": macro_micro_score,
        "news": news,
        "news_score": news_score,
        "news_label": news_label,
        "freshness": freshness,
    }


def build_reasoning_pillars(eval_data: Dict[str, Any], macro: MacroSnapshot) -> List[ReasoningPillar]:
    card: ScreenerStockCard = eval_data["card"]
    fund: FundamentalMetrics = eval_data["fundamentals"]
    tech: TechnicalMetrics = eval_data["technicals"]
    fc: TimeSeriesForecast = eval_data["forecast"]
    news: List[NewsItem] = eval_data["news"]
    sector_map = {s.industry: s for s in macro.sector_trends}
    st = sector_map.get(card.industry)

    f_details = list(fund.highlights)
    if fund.pe_ratio is not None:
        f_details.append(f"Trailing PE: {fund.pe_ratio}x | Forward PE: {fund.forward_pe or 'N/A'}x | P/B: {fund.pb_ratio or 'N/A'}x")
    if fund.roe_pct is not None or fund.operating_margin_pct is not None:
        f_details.append(f"ROE: {fund.roe_pct or 'N/A'}% | Operating Margin: {fund.operating_margin_pct or 'N/A'}% | D/E: {fund.debt_to_equity if fund.debt_to_equity is not None else 'N/A'}")
    if fund.red_flags:
        f_details.append(f"Watchpoint: {fund.red_flags[0]}")

    t_details = [
        f"Trend Regime: {tech.trend_regime} (LTP ₹{tech.ltp:,.2f} vs 50DMA ₹{tech.dma_50 or 0:,.2f} & 200DMA ₹{tech.dma_200 or 0:,.2f}).",
        f"Momentum: RSI(14) at {tech.rsi_14 or 'N/A'}, MACD {'above' if (tech.macd or 0) > (tech.macd_signal or 0) else 'below'} signal line.",
        f"Relative Strength vs NIFTY 50 (3M): {tech.relative_strength_vs_nifty_3m or 0:+.1f}% | Distance from 52W High: {tech.pct_from_52w_high or 0:+.1f}%.",
    ]

    fc_details = [
        f"Blended {fc.horizon_months}M Target: ₹{fc.blended_target_price:,.2f} ({fc.expected_return_pct:+.1f}%) combining Damped ETS (₹{fc.ets_target_price:,.2f}) & ARIMA(1,1,1) (₹{fc.arima_target_price:,.2f}).",
        f"80% Statistical Confidence Cone: ₹{fc.ci_80_low:,.2f} – ₹{fc.ci_80_high:,.2f}.",
        f"Walk-Forward Out-of-Sample Backtest: {fc.backtest_mape_pct:.1f}% MAPE, {fc.backtest_directional_accuracy_pct:.0f}% directional accuracy, {fc.model_agreement_score:.0f}% model agreement.",
    ]

    m_details = [
        f"Market Regime: {macro.market_regime}.",
        (
            f"{card.industry} Sector Regime: {st.regime} (1M: {st.return_1m_pct:+.1f}%, 3M: {st.return_3m_pct:+.1f}%, RS vs Nifty: {st.relative_strength_vs_nifty:+.1f}%, Breadth >50DMA: {st.breadth_pct:.0f}%)."
            if st
            else f"Macro benchmark summary: {macro.macro_summary}"
        ),
    ]

    n_details = (
        [f"[{n.sentiment_label}] {n.title} ({n.source})" for n in news[:3]]
        if news
        else ["No adverse or material breaking news headlines detected in the latest cycle."]
    )

    return [
        ReasoningPillar(
            title="Financials & Fundamentals",
            score=fund.fundamental_score,
            verdict=f"{fund.valuation_label} valuation with {fund.fundamental_score:.0f}/100 fundamental quality",
            details=f_details[:4],
        ),
        ReasoningPillar(
            title="Time-Series Forecasting",
            score=fc.forecast_score,
            verdict=f"{fc.expected_return_pct:+.1f}% projected over {fc.horizon_months}M ({fc.backtest_mape_pct:.1f}% backtest MAPE)",
            details=fc_details,
        ),
        ReasoningPillar(
            title="Technicals & Micro-Trends",
            score=tech.technical_score,
            verdict=f"{tech.trend_regime} (RSI {tech.rsi_14 or 'N/A'})",
            details=t_details,
        ),
        ReasoningPillar(
            title="Macro & Sector Rotation",
            score=eval_data["macro_micro_score"],
            verdict=f"{st.regime} sector in {macro.market_regime}" if st else macro.market_regime,
            details=m_details,
        ),
        ReasoningPillar(
            title="Current News & Catalysts",
            score=eval_data["news_score"],
            verdict=f"{eval_data['news_label']} sentiment across {len(news)} recent headlines",
            details=n_details,
        ),
    ]


class ScreenerService:
    def __init__(self) -> None:
        self._last_scan: Optional[Tuple[float, ScreenerResponse]] = None
        self._last_cards_by_sym: Dict[str, ScreenerStockCard] = {}

    def get_cached_cards(self) -> Dict[str, ScreenerStockCard]:
        return self._last_cards_by_sym

    def run_screen(self, horizon_months: int = 9, force_refresh: bool = False) -> ScreenerResponse:
        now = time.time()
        if not force_refresh and self._last_scan is not None and (now - self._last_scan[0]) < 240:
            cached_ts, cached_resp = self._last_scan
            if cached_resp.horizon_months == horizon_months:
                return cached_resp.model_copy(
                    update={"freshness": compute_freshness(cached_ts, cached_resp.freshness.source)}
                )

        symbols = [s.symbol for s in UNIVERSE]
        ohlcv_map = market_data_service.fetch_batch_ohlcv(symbols, force_refresh=force_refresh, period="18mo")
        fund_map = market_data_service.fetch_fundamentals(symbols, force_refresh=force_refresh)
        macro = macro_news_service.get_macro_snapshot(universe_ohlcv=ohlcv_map, force_refresh=force_refresh)

        # First pass: quant + fundamentals + time-series forecast across all scanned stocks (super fast!)
        prelim: List[Dict[str, Any]] = []
        oldest_ts = now
        sources_seen = set()

        def _eval_one(sym: str) -> Optional[Dict[str, Any]]:
            entry = ohlcv_map.get(sym)
            if not entry:
                return None
            f_entry = fund_map.get(sym)
            f_raw = f_entry[1] if f_entry else None
            try:
                return evaluate_single_stock(
                    symbol=sym,
                    ohlcv_entry=entry,
                    fund_raw=f_raw,
                    macro=macro,
                    horizon_months=horizon_months,
                    fetch_news=False,
                    include_forecast_series=False,
                )
            except Exception as exc:
                logger.warning("Screener evaluation failed for %s: %s", sym, exc)
                return None

        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(_eval_one, sym) for sym in symbols]
            for fut in as_completed(futs):
                res = fut.result()
                if res:
                    prelim.append(res)
                    ts_val = ohlcv_map[res["card"].symbol][0]
                    oldest_ts = min(oldest_ts, ts_val)
                    sources_seen.add(ohlcv_map[res["card"].symbol][1])

        # Second pass: enrich top candidates (top 25 overall + top 5 per cap bucket) with live current news sentiment!
        prelim.sort(key=lambda x: x["card"].composite_score, reverse=True)
        enrich_syms = set(r["card"].symbol for r in prelim[:25])
        for cap in ("Large Cap", "Mid Cap", "Small Cap"):
            cap_list = [r for r in prelim if r["card"].cap_category == cap]
            for r in cap_list[:10]:
                enrich_syms.add(r["card"].symbol)

        def _enrich_news(item: Dict[str, Any]) -> None:
            card: ScreenerStockCard = item["card"]
            news = macro_news_service.fetch_stock_news(card.symbol, card.name, limit=4, force_refresh=force_refresh)
            n_score, n_label, headline = compute_news_score(news)
            # Re-blend composite score with live news score
            new_comp = round(
                float(
                    np.clip(
                        0.34 * card.fundamental_score
                        + 0.22 * card.technical_score
                        + 0.22 * card.forecast_score
                        + 0.12 * card.macro_micro_score
                        + 0.10 * n_score,
                        5.0,
                        98.0,
                    )
                ),
                1,
            )
            card.news_score = n_score
            card.news_sentiment_label = n_label
            card.headline_preview = headline
            card.composite_score = new_comp
            card.action = derive_action(new_comp, item["targets"])

        with ThreadPoolExecutor(max_workers=10) as pool:
            futs = [pool.submit(_enrich_news, item) for item in prelim if item["card"].symbol in enrich_syms]
            for fut in as_completed(futs):
                fut.result()

        cards = [r["card"] for r in prelim]
        cards.sort(key=lambda c: c.composite_score, reverse=True)
        self._last_cards_by_sym = {c.symbol: c for c in cards}

        # Top 10 Overall (diversified across major industries — max 2 per industry so Top 10 truly spans major industries!)
        top_10_overall: List[ScreenerStockCard] = []
        ind_counts: Dict[str, int] = {}
        for c in cards:
            if ind_counts.get(c.industry, 0) < 2:
                top_10_overall.append(c)
                ind_counts[c.industry] = ind_counts.get(c.industry, 0) + 1
            if len(top_10_overall) == 10:
                break
        if len(top_10_overall) < 10:
            picked = {c.symbol for c in top_10_overall}
            for c in cards:
                if c.symbol not in picked:
                    top_10_overall.append(c)
                if len(top_10_overall) == 10:
                    break

        top_10_by_cap: Dict[str, List[ScreenerStockCard]] = {
            cap: [c for c in cards if c.cap_category == cap][:10]
            for cap in ("Large Cap", "Mid Cap", "Small Cap")
        }

        top_10_by_industry: Dict[str, List[ScreenerStockCard]] = {
            ind: [c for c in cards if c.industry == ind][:10]
            for ind in MAJOR_INDUSTRIES
        }

        src_label = " + ".join(sorted(sources_seen)) if sources_seen else "Yahoo Finance NSE Live"
        resp = ScreenerResponse(
            generated_at_utc=datetime.now(timezone.utc).isoformat(),
            horizon_months=horizon_months,
            total_universe_scanned=len(cards),
            top_10_overall=top_10_overall,
            top_10_by_cap=top_10_by_cap,
            top_10_by_industry=top_10_by_industry,
            industries=MAJOR_INDUSTRIES,
            macro=macro,
            freshness=compute_freshness(oldest_ts, src_label),
        )
        self._last_scan = (now, resp)
        return resp


screener_service = ScreenerService()
