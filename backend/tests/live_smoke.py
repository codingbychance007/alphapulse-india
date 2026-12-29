"""Live end-to-end smoke test verifying real NSE quotes, freshness, time-series forecasts, news, and Kite/Coin portfolio advisor."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.analytics.screener import screener_service
from app.main import get_stock_deep_dive
from app.portfolio.advisor import portfolio_advisor_service


def main() -> None:
    t0 = time.time()
    print("1) Running LIVE NSE Screener...")
    scr = screener_service.run_screen(horizon_months=9, force_refresh=True)
    print(
        f"   Scanned {scr.total_universe_scanned} stocks in {time.time() - t0:.1f}s | "
        f"Freshness: {scr.freshness.status} ({scr.freshness.source})"
    )
    print(f"   Macro: {scr.macro.macro_summary}")
    print("   Top 5 Overall:", [(s.symbol, s.cap_category, s.industry, s.composite_score, s.action) for s in scr.top_10_overall[:5]])
    for cap in ("Large Cap", "Mid Cap", "Small Cap"):
        print(f"   Top 3 {cap}:", [(s.symbol, s.composite_score, s.expected_upside_pct) for s in scr.top_10_by_cap.get(cap, [])[:3]])

    assert scr.total_universe_scanned >= 50, f"Too few stocks scanned: {scr.total_universe_scanned}"
    assert len(scr.top_10_overall) == 10
    for cap in ("Large Cap", "Mid Cap", "Small Cap"):
        assert len(scr.top_10_by_cap.get(cap, [])) == 10, f"{cap} had {len(scr.top_10_by_cap.get(cap, []))} stocks"

    top_sym = scr.top_10_overall[0].symbol
    print(f"\n2) Running Screen 2 Deep Dive + 4-Agent Verification on {top_sym}...")
    dd = get_stock_deep_dive(symbol=top_sym, horizon_months=9, force_refresh=False, use_cli=False)
    print(
        f"   {dd.symbol} LTP ₹{dd.technicals.ltp} | Target ₹{dd.targets.target_low}–₹{dd.targets.target_high} | "
        f"SL ₹{dd.targets.stop_loss_structural}–₹{dd.targets.stop_loss_tight} | "
        f"Confidence {dd.targets.confidence_score}% ({dd.targets.confidence_tier})"
    )
    print(f"   Forecast: {dd.forecast.model_used} -> ₹{dd.forecast.blended_target_price} (MAPE {dd.forecast.backtest_mape_pct}%)")
    print(f"   News fetched: {len(dd.news)} | Verification: {dd.verification.overall_status} ({dd.verification.consensus_agreement_pct}%)")
    assert len(dd.verification.agent_reports) == 4
    assert len(dd.forecast.series) >= 40

    print("\n3) Running Screen 3 Kite + Coin Portfolio Advisor...")
    port = portfolio_advisor_service.analyze_portfolio(horizon_months=9, force_refresh=False)
    print(
        f"   Mode: {port.summary.data_mode} | Total Value: ₹{port.summary.total_current_value:,.0f} | "
        f"P&L: {port.summary.total_pnl_pct:+.1f}% | Health: {port.summary.portfolio_health_score}/100"
    )
    print(f"   Equities: {len(port.equity_holdings)} | Coin MFs: {len(port.coin_mf_holdings)} | Shifts: {len(port.shift_suggestions)}")
    for s in port.shift_suggestions[:3]:
        print(f"   Shift [{s.priority}]: {s.from_symbol} ({s.from_platform}) -> {s.to_symbol} (+{s.score_improvement} pts)")
    print(f"   Portfolio Verification: {port.verification.overall_status}")

    print("\nALL LIVE SMOKE CHECKS PASSED!")


if __name__ == "__main__":
    main()
