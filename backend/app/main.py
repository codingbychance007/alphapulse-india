"""FastAPI Backend for Indian Stock Analyzer & Portfolio Advisor (Kite + Coin + Multi-Agent Verifier)."""

from __future__ import annotations

import html
import logging
import re
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.agents.llm_providers import get_agent_environment_status
from app.agents.orchestrator import verify_stock_analysis
from app.analytics.screener import build_reasoning_pillars, evaluate_single_stock, screener_service
from app.data.kite_client import kite_service
from app.data.macro_news import macro_news_service
from app.data.market_data import market_data_service
from app.models.schemas import (
    AgentEnvironmentStatus,
    KiteStatusResponse,
    PortfolioAnalysisResponse,
    ScreenerResponse,
    StockDeepDiveResponse,
)
from app.portfolio.advisor import portfolio_advisor_service

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AlphaPulse India — Stock Screener & Kite/Coin Portfolio Analyzer",
    version="1.0.0",
    description="Multi-agent verified NSE stock screener, time-series forecaster, and Zerodha Kite & Coin portfolio advisor.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class KiteConfigureRequest(BaseModel):
    api_key: str
    api_secret: str = ""
    access_token: str = ""


class KiteTokenExchangeRequest(BaseModel):
    request_token: str


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "kite_connected": kite_service.is_connected,
        "agents": get_agent_environment_status().model_dump(),
    }


@app.get("/api/agents/status", response_model=AgentEnvironmentStatus)
def agent_status() -> AgentEnvironmentStatus:
    return get_agent_environment_status()


@app.get("/api/kite/status", response_model=KiteStatusResponse)
def kite_status() -> KiteStatusResponse:
    return KiteStatusResponse(**kite_service.status())


@app.post("/api/kite/configure", response_model=KiteStatusResponse)
def kite_configure(body: KiteConfigureRequest) -> KiteStatusResponse:
    if not body.api_key.strip():
        raise HTTPException(status_code=400, detail="Kite API key is required.")
    return KiteStatusResponse(**kite_service.configure(body.api_key, body.api_secret, body.access_token))


@app.post("/api/kite/exchange-token", response_model=KiteStatusResponse)
def kite_exchange_token(body: KiteTokenExchangeRequest) -> KiteStatusResponse:
    try:
        return KiteStatusResponse(**kite_service.complete_login(body.request_token))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Kite token exchange failed: {exc}")


@app.get("/api/kite/callback", response_class=HTMLResponse)
def kite_callback(request_token: Optional[str] = None, status: Optional[str] = None) -> HTMLResponse:
    if (status and status.lower() != "success") or not request_token:
        return HTMLResponse("<h3>Zerodha Kite Login Cancelled</h3><p>No valid request_token received.</p>", status_code=400)
    try:
        kite_service.complete_login(request_token)
        return HTMLResponse(
            """
            <html><body style="font-family:system-ui;background:#090d16;color:#e2e8f0;display:flex;align-items:center;justify-content:center;height:100vh;">
            <div style="text-align:center;padding:32px;border:1px solid #1e293b;border-radius:12px;background:#0f172a;">
              <h2 style="color:#34d399;">Zerodha Kite Connected!</h2>
              <p>Live quotes, Kite equities & Coin mutual funds are now active.</p>
              <a href="http://localhost:5173" style="color:#38bdf8;">Return to AlphaPulse Dashboard</a>
            </div>
            </body></html>
            """
        )
    except Exception as exc:
        safe_err = html.escape(str(exc))
        return HTMLResponse(f"<h3>Kite Authentication Error</h3><p>{safe_err}</p>", status_code=400)


@app.post("/api/kite/disconnect", response_model=KiteStatusResponse)
def kite_disconnect() -> KiteStatusResponse:
    return KiteStatusResponse(**kite_service.disconnect())


@app.get("/api/screener", response_model=ScreenerResponse)
def get_screener(
    horizon_months: int = Query(default=9, ge=3, le=24),
    force_refresh: bool = Query(default=False),
) -> ScreenerResponse:
    """Screen NSE universe for Top 10 overall across major industries & Top 10 per Large/Mid/Small Cap."""
    return screener_service.run_screen(horizon_months=horizon_months, force_refresh=force_refresh)


@app.get("/api/stock/{symbol}", response_model=StockDeepDiveResponse)
def get_stock_deep_dive(
    symbol: str,
    horizon_months: int = Query(default=9, ge=3, le=24),
    force_refresh: bool = Query(default=False),
    use_cli: bool = Query(default=True),
) -> StockDeepDiveResponse:
    """Screen 2: Deep dive reasoning, time-series forecast, target/stop-loss range, and 4-agent verification."""
    clean_sym = symbol.upper().replace(".NS", "").strip()
    if not clean_sym or not re.fullmatch(r"[A-Z0-9&\-]{1,20}", clean_sym):
        raise HTTPException(status_code=400, detail="Invalid NSE symbol format.")

    ohlcv_entry = market_data_service.fetch_single_ohlcv(clean_sym, force_refresh=force_refresh, period="18mo")
    if ohlcv_entry is None:
        raise HTTPException(
            status_code=404,
            detail=f"Could not fetch live NSE market data for '{clean_sym}'. Please verify the NSE trading symbol.",
        )

    fund_map = market_data_service.fetch_fundamentals([clean_sym], force_refresh=force_refresh)
    fund_raw = fund_map[clean_sym][1] if clean_sym in fund_map else None
    macro = macro_news_service.get_macro_snapshot(force_refresh=force_refresh)

    eval_data = evaluate_single_stock(
        symbol=clean_sym,
        ohlcv_entry=ohlcv_entry,
        fund_raw=fund_raw,
        macro=macro,
        horizon_months=horizon_months,
        fetch_news=True,
        include_forecast_series=True,
    )

    card = eval_data["card"]
    fund = eval_data["fundamentals"]
    tech = eval_data["technicals"]
    fc = eval_data["forecast"]
    targets = eval_data["targets"]
    news = eval_data["news"]
    freshness = eval_data["freshness"]

    verification = verify_stock_analysis(
        symbol=card.symbol,
        name=card.name,
        industry=card.industry,
        action=card.action,
        composite_score=card.composite_score,
        fund=fund,
        tech=tech,
        fc=fc,
        targets=targets,
        macro=macro,
        news=news,
        freshness=freshness,
        use_external_clis=use_cli,
    )

    # Apply transparent confidence adjustment from the independent Verifier Agent
    adjusted_conf = round(max(25.0, min(95.0, targets.confidence_score + verification.confidence_adjustment)), 1)
    targets.confidence_score = adjusted_conf
    targets.confidence_tier = "High" if adjusted_conf >= 74 else ("Medium" if adjusted_conf >= 58 else "Low")

    pillars = build_reasoning_pillars(eval_data, macro)

    key_risks = list(fund.red_flags)
    for rep in verification.agent_reports:
        for fl in rep.flags:
            if fl not in key_risks:
                key_risks.append(fl)
    if not key_risks:
        key_risks.append(f"Market beta & broad NIFTY drawdown risk; respect positional stop-loss ₹{targets.stop_loss_structural:,.0f}.")

    avg_news_sent = round(sum(n.sentiment_score for n in news) / len(news), 2) if news else 0.0

    exec_summary = (
        f"{card.name} ({card.symbol}) earns a {card.action} rating ({card.composite_score:.1f}/100) for a {targets.horizon_label} horizon. "
        f"Current LTP ₹{tech.ltp:,.2f} targets ₹{targets.target_low:,.0f}–₹{targets.target_high:,.0f} ({targets.expected_upside_base_pct:+.1f}% base upside) "
        f"with a calibrated stop-loss band of ₹{targets.stop_loss_structural:,.0f}–₹{targets.stop_loss_tight:,.0f} "
        f"(R:R {targets.risk_reward_ratio:.2f}x, {targets.confidence_tier} confidence {targets.confidence_score:.0f}%). "
        f"{verification.final_verdict}"
    )

    return StockDeepDiveResponse(
        symbol=card.symbol,
        yf_symbol=card.yf_symbol,
        name=card.name,
        industry=card.industry,
        cap_category=card.cap_category,
        action=card.action,
        composite_score=card.composite_score,
        executive_summary=exec_summary,
        targets=targets,
        fundamentals=fund,
        technicals=tech,
        forecast=fc,
        macro_context=macro,
        news=news,
        news_sentiment_score=avg_news_sent,
        reasoning_pillars=pillars,
        key_risks=key_risks[:6],
        verification=verification,
        freshness=freshness,
    )


@app.get("/api/portfolio", response_model=PortfolioAnalysisResponse)
def get_portfolio_analysis(
    horizon_months: int = Query(default=9, ge=3, le=24),
    force_refresh: bool = Query(default=False),
) -> PortfolioAnalysisResponse:
    """Screen 3: Analyze Kite equities & Coin mutual funds with Hold/Trim/Sell + Shift recommendations."""
    return portfolio_advisor_service.analyze_portfolio(
        horizon_months=horizon_months, force_refresh=force_refresh
    )


@app.post("/api/portfolio/upload-csv")
async def upload_portfolio_csv(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
        counts = portfolio_advisor_service.load_csv_portfolio(text)
        return {"status": "ok", **counts}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/portfolio/clear-csv")
def clear_portfolio_csv() -> dict:
    portfolio_advisor_service.clear_csv_portfolio()
    return {"status": "ok"}
