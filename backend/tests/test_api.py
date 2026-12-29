"""Automated unit & integration tests for forecasting, fundamentals, technicals, multi-agent verifier, and APIs."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.analytics.forecasting import run_time_series_forecast
from app.analytics.fundamentals import analyze_fundamentals
from app.analytics.screener import compute_price_targets
from app.analytics.technicals import analyze_technicals
from app.agents.orchestrator import verify_stock_analysis
from app.data.macro_news import score_headline_sentiment
from app.data.market_data import compute_freshness
from app.data.sample_portfolio import parse_zerodha_holdings_csv
from app.main import app
from app.models.schemas import MacroIndicator, MacroSnapshot, NewsItem, SectorTrend

client = TestClient(app)


def _synthetic_ohlcv(n_days: int = 360, start_price: float = 1000.0, drift: float = 0.0008) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.bdate_range(end="2026-12-28", periods=n_days)
    rets = rng.normal(drift, 0.014, size=n_days)
    close = start_price * np.exp(np.cumsum(rets))
    high = close * (1 + rng.uniform(0.003, 0.018, size=n_days))
    low = close * (1 - rng.uniform(0.003, 0.018, size=n_days))
    open_p = close * (1 + rng.normal(0, 0.004, size=n_days))
    vol = rng.integers(500_000, 3_500_000, size=n_days).astype(float)
    return pd.DataFrame({"Open": open_p, "High": high, "Low": low, "Close": close, "Volume": vol}, index=dates)


def test_time_series_forecast_math_and_intervals():
    df = _synthetic_ohlcv()
    fc = run_time_series_forecast(df, horizon_months=9, include_series=True)
    assert fc.ets_target_price > 0
    assert fc.arima_target_price > 0
    assert fc.ci_95_low <= fc.ci_80_low <= fc.blended_target_price <= fc.ci_80_high <= fc.ci_95_high
    assert 0 < fc.backtest_mape_pct <= 40
    assert len(fc.series) > 40


def test_fundamentals_technicals_targets_and_multi_agent_verifier():
    df = _synthetic_ohlcv(drift=0.001)
    fund = analyze_fundamentals(
        {
            "pe_ratio": 22.0,
            "forward_pe": 18.5,
            "pb_ratio": 3.4,
            "roe_pct": 21.5,
            "debt_to_equity": 0.25,
            "revenue_growth_pct": 19.2,
            "earnings_growth_pct": 23.0,
            "operating_margin_pct": 22.0,
            "free_cash_flow_cr": 4500.0,
        },
        industry="Information Technology",
    )
    tech = analyze_technicals(df, nifty_3m_return=2.0)
    fc = run_time_series_forecast(df, horizon_months=9, include_series=False)
    targets = compute_price_targets(tech.ltp, fund, tech, fc, horizon_months=9)

    assert targets.stop_loss_structural < targets.stop_loss_tight < tech.ltp
    assert targets.target_low <= targets.target_base <= targets.target_high
    assert 0 < targets.confidence_score <= 100

    freshness = compute_freshness(pd.Timestamp.now(tz="UTC").timestamp(), "Unit Test Live")
    macro = MacroSnapshot(
        indicators=[MacroIndicator(symbol="^NSEI", name="NIFTY 50", value=25000.0, change_pct=0.5, trend="Bullish")],
        sector_trends=[SectorTrend(industry="Information Technology", return_1m_pct=4.0, return_3m_pct=9.0, relative_strength_vs_nifty=5.0, regime="Leading", breadth_pct=80.0)],
        market_regime="Risk-On Uptrend",
        macro_summary="Healthy uptrend",
        freshness=freshness,
    )
    audit = verify_stock_analysis(
        symbol="TCS",
        name="Tata Consultancy Services",
        industry="Information Technology",
        action="BUY",
        composite_score=76.0,
        fund=fund,
        tech=tech,
        fc=fc,
        targets=targets,
        macro=macro,
        news=[NewsItem(title="TCS wins $1.5B cloud transformation contract", source="ET", published_at="2026-12-28T09:00:00Z", url="https://example.com", sentiment_score=0.7, sentiment_label="Positive", catalyst_tag="Order / Contract Win")],
        freshness=freshness,
        use_external_clis=False,
    )
    assert len(audit.agent_reports) == 4
    assert audit.consensus_agreement_pct >= 50.0
    assert len(audit.checks_passed) + len(audit.checks_flagged) == 5
    assert len(audit.checks_passed) >= 2


def test_headline_sentiment_and_csv_parser():
    pos_score, pos_label, cat = score_headline_sentiment("HDFC Bank profit jumps 18% beating Q3 estimates")
    assert pos_label == "Positive" and pos_score > 0 and cat == "Earnings / Results"

    neg_score, neg_label, _ = score_headline_sentiment("Company faces SEBI probe and penalty amid profit fall")
    assert neg_label == "Negative" and neg_score < 0

    csv_data = (
        'Instrument,Qty.,Avg. cost,LTP\n'
        '"HDFCBANK","20","1,500.50","1,720.25"\n'
        '"Parag Parikh Flexi Cap Fund - Direct Plan - Growth","500","65.40","85.10"\n'
    )
    parsed = parse_zerodha_holdings_csv(csv_data)
    assert len(parsed["equities"]) == 1
    assert parsed["equities"][0]["tradingsymbol"] == "HDFCBANK"
    assert parsed["equities"][0]["average_price"] == 1500.50
    assert len(parsed["mutual_funds"]) == 1


def test_qa_regressions_fundamentals_rsi_tz_overlay_and_staleness():
    # 1. Negative forward_pe and negative debt_to_equity must trigger red flags, never bullish highlights
    bad_fund = analyze_fundamentals(
        {"pe_ratio": 25.0, "forward_pe": -12.0, "debt_to_equity": -1.2, "roe_pct": 10.0},
        industry="Information Technology",
    )
    assert any("Negative forward earnings" in rf for rf in bad_fund.red_flags)
    assert any("Negative shareholders' equity" in rf for rf in bad_fund.red_flags)
    assert not any("Fortress" in h for h in bad_fund.highlights)

    # 2. Flat price series should give neutral RSI = 50.0, not 100.0
    dates = pd.bdate_range(end="2026-12-28", periods=60)
    flat_df = pd.DataFrame(
        {"Open": 100.0, "High": 100.0, "Low": 100.0, "Close": 100.0, "Volume": 1000.0},
        index=dates,
    )
    flat_tech = analyze_technicals(flat_df)
    assert flat_tech.rsi_14 == 50.0

    # 3. tz-aware DataFrame + Kite LTP overlay must not raise TypeError
    from app.data.market_data import market_data_service

    tz_df = _synthetic_ohlcv(n_days=60)
    tz_df.index = tz_df.index.tz_localize("Asia/Kolkata")
    overlaid, src = market_data_service._overlay_kite_ltp(
        "HDFCBANK",
        tz_df,
        {"HDFCBANK": {"ltp": 1800.0, "open": 1790.0, "high": 1810.0, "low": 1785.0, "volume": 2000000, "timestamp": "2026-12-28 15:29:00+05:30"}},
    )
    assert "Kite" in src
    assert float(overlaid["Close"].iloc[-1]) == 1800.0
    assert overlaid.index.tz is None

    # 4. Outdated latest candle (>7d old) must mark freshness as STALE
    old_freshness = compute_freshness(
        pd.Timestamp.now(tz="UTC").timestamp(),
        "Test Source",
        latest_bar_date=pd.Timestamp("2025-01-10"),
    )
    assert old_freshness.status == "STALE"


def test_health_and_kite_status_endpoints():
    r1 = client.get("/api/health")
    assert r1.status_code == 200
    assert r1.json()["status"] == "ok"

    r2 = client.get("/api/kite/status")
    assert r2.status_code == 200
    assert "connected" in r2.json()

    r3 = client.get("/api/agents/status")
    assert r3.status_code == 200
    assert "active_mode" in r3.json()
