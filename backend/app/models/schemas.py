from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


CapCategory = Literal["Large Cap", "Mid Cap", "Small Cap"]
RecommendationAction = Literal["STRONG BUY", "BUY", "HOLD", "ACCUMULATE", "TRIM", "SELL"]
ConfidenceTier = Literal["High", "Medium", "Low"]
FreshnessStatus = Literal["LIVE", "FRESH", "AGING", "STALE", "DEMO"]


class DataFreshness(BaseModel):
    as_of_utc: str
    age_seconds: float
    status: FreshnessStatus
    source: str
    note: str = ""


class MacroIndicator(BaseModel):
    symbol: str
    name: str
    value: Optional[float] = None
    change_pct: Optional[float] = None
    trend: Literal["Bullish", "Neutral", "Bearish", "Elevated"] = "Neutral"
    impact_note: str = ""


class SectorTrend(BaseModel):
    industry: str
    return_1m_pct: float = 0.0
    return_3m_pct: float = 0.0
    relative_strength_vs_nifty: float = 0.0
    regime: Literal["Leading", "Improving", "Weakening", "Lagging"] = "Neutral" if False else "Improving"
    breadth_pct: float = 50.0


class MacroSnapshot(BaseModel):
    indicators: List[MacroIndicator]
    sector_trends: List[SectorTrend]
    market_regime: str
    macro_summary: str
    freshness: DataFreshness


class NewsItem(BaseModel):
    title: str
    source: str
    published_at: str
    url: str
    sentiment_score: float = Field(ge=-1.0, le=1.0)
    sentiment_label: Literal["Positive", "Neutral", "Negative"]
    catalyst_tag: Optional[str] = None


class FundamentalMetrics(BaseModel):
    market_cap_cr: Optional[float] = None
    pe_ratio: Optional[float] = None
    forward_pe: Optional[float] = None
    pb_ratio: Optional[float] = None
    roe_pct: Optional[float] = None
    roa_pct: Optional[float] = None
    debt_to_equity: Optional[float] = None
    revenue_growth_pct: Optional[float] = None
    earnings_growth_pct: Optional[float] = None
    operating_margin_pct: Optional[float] = None
    dividend_yield_pct: Optional[float] = None
    free_cash_flow_cr: Optional[float] = None
    promoter_or_insider_pct: Optional[float] = None
    beta: Optional[float] = None
    fundamental_score: float = Field(ge=0, le=100)
    valuation_label: str = "Fair"
    highlights: List[str] = Field(default_factory=list)
    red_flags: List[str] = Field(default_factory=list)


class TechnicalMetrics(BaseModel):
    ltp: float
    prev_close: float
    day_change_pct: float
    dma_50: Optional[float] = None
    dma_200: Optional[float] = None
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    atr_14: Optional[float] = None
    atr_pct: Optional[float] = None
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None
    pct_from_52w_high: Optional[float] = None
    return_1m_pct: Optional[float] = None
    return_3m_pct: Optional[float] = None
    return_6m_pct: Optional[float] = None
    return_1y_pct: Optional[float] = None
    volume_ratio_20d: Optional[float] = None
    relative_strength_vs_nifty_3m: Optional[float] = None
    trend_regime: str = "Consolidating"
    technical_score: float = Field(ge=0, le=100)


class ForecastPoint(BaseModel):
    date: str
    actual: Optional[float] = None
    dma_50: Optional[float] = None
    dma_200: Optional[float] = None
    forecast: Optional[float] = None
    lower_80: Optional[float] = None
    upper_80: Optional[float] = None
    lower_95: Optional[float] = None
    upper_95: Optional[float] = None


class TimeSeriesForecast(BaseModel):
    horizon_months: int = 9
    model_used: str
    ets_target_price: float
    arima_target_price: float
    blended_target_price: float
    expected_return_pct: float
    ci_80_low: float
    ci_80_high: float
    ci_95_low: float
    ci_95_high: float
    backtest_mape_pct: float
    backtest_directional_accuracy_pct: float
    model_agreement_score: float = Field(ge=0, le=100)
    forecast_score: float = Field(ge=0, le=100)
    series: List[ForecastPoint] = Field(default_factory=list)


class PriceTargets(BaseModel):
    horizon_label: str = "6–12 Months"
    target_low: float
    target_base: float
    target_high: float
    expected_upside_low_pct: float
    expected_upside_base_pct: float
    expected_upside_high_pct: float
    stop_loss_tight: float
    stop_loss_structural: float
    stop_loss_risk_pct: float
    risk_reward_ratio: float
    confidence_score: float = Field(ge=0, le=100)
    confidence_tier: ConfidenceTier


class AgentCheckReport(BaseModel):
    agent_name: str
    provider: str
    role: str
    status: Literal["VERIFIED", "CAUTION", "CONFLICT", "FALLBACK"]
    stance: str
    summary: str
    key_points: List[str] = Field(default_factory=list)
    flags: List[str] = Field(default_factory=list)
    latency_ms: int = 0


class VerificationAudit(BaseModel):
    overall_status: Literal["VERIFIED", "VERIFIED_WITH_CAUTIONS", "NEEDS_REVIEW"]
    consensus_agreement_pct: float = Field(ge=0, le=100)
    confidence_adjustment: float = 0.0
    checks_passed: List[str] = Field(default_factory=list)
    checks_flagged: List[str] = Field(default_factory=list)
    final_verdict: str
    agent_reports: List[AgentCheckReport] = Field(default_factory=list)


class ScreenerStockCard(BaseModel):
    symbol: str
    yf_symbol: str
    name: str
    industry: str
    cap_category: CapCategory
    ltp: float
    day_change_pct: float
    market_cap_cr: Optional[float] = None
    pe_ratio: Optional[float] = None
    roe_pct: Optional[float] = None
    revenue_growth_pct: Optional[float] = None
    composite_score: float = Field(ge=0, le=100)
    fundamental_score: float
    technical_score: float
    forecast_score: float
    macro_micro_score: float
    news_score: float
    action: RecommendationAction
    target_low: float
    target_high: float
    expected_upside_pct: float
    stop_loss_low: float
    stop_loss_high: float
    risk_reward_ratio: float
    confidence_score: float
    confidence_tier: ConfidenceTier
    forecast_model: str
    news_sentiment_label: Literal["Positive", "Neutral", "Negative"]
    headline_preview: str = ""
    one_line_thesis: str
    freshness: DataFreshness


class ScreenerResponse(BaseModel):
    generated_at_utc: str
    horizon_months: int
    total_universe_scanned: int
    top_10_overall: List[ScreenerStockCard]
    top_10_by_cap: Dict[str, List[ScreenerStockCard]]
    top_10_by_industry: Dict[str, List[ScreenerStockCard]]
    industries: List[str]
    macro: MacroSnapshot
    freshness: DataFreshness


class ReasoningPillar(BaseModel):
    title: str
    score: float = Field(ge=0, le=100)
    verdict: str
    details: List[str]


class StockDeepDiveResponse(BaseModel):
    symbol: str
    yf_symbol: str
    name: str
    industry: str
    cap_category: CapCategory
    action: RecommendationAction
    composite_score: float
    executive_summary: str
    targets: PriceTargets
    fundamentals: FundamentalMetrics
    technicals: TechnicalMetrics
    forecast: TimeSeriesForecast
    macro_context: MacroSnapshot
    news: List[NewsItem]
    news_sentiment_score: float
    reasoning_pillars: List[ReasoningPillar]
    key_risks: List[str]
    verification: VerificationAudit
    freshness: DataFreshness


class PortfolioHoldingRecommendation(BaseModel):
    instrument_type: Literal["EQUITY", "MUTUAL_FUND"]
    source_platform: Literal["Kite", "Coin"]
    symbol: str
    name: str
    industry_or_category: str
    cap_category: str
    quantity: float
    avg_price: float
    ltp: float
    invested_value: float
    current_value: float
    pnl_abs: float
    pnl_pct: float
    weight_pct: float
    composite_score: float
    action: Literal["HOLD", "ACCUMULATE", "TRIM", "SELL"]
    confidence_score: float
    confidence_tier: ConfidenceTier
    target_low: Optional[float] = None
    target_high: Optional[float] = None
    stop_loss_low: Optional[float] = None
    stop_loss_high: Optional[float] = None
    reasoning: List[str]
    risk_flags: List[str] = Field(default_factory=list)
    tax_note: str = ""


class ShiftSuggestion(BaseModel):
    priority: Literal["HIGH", "MEDIUM", "LOW"]
    shift_type: Literal["EQUITY_TO_EQUITY", "MF_TO_MF"] = "EQUITY_TO_EQUITY"
    from_symbol: str
    from_name: str
    from_platform: Literal["Kite", "Coin"]
    suggested_trim_pct: float
    estimated_capital_inr: float
    to_symbol: str
    to_name: str
    to_platform: Literal["Kite", "Coin"] = "Kite"
    to_industry: str
    to_cap_category: str
    rationale: str
    score_improvement: float
    diversification_impact: str


class PortfolioSummary(BaseModel):
    data_mode: Literal["LIVE_KITE_COIN", "CSV_UPLOAD", "DEMO_PORTFOLIO"]
    total_invested: float
    total_current_value: float
    total_pnl_abs: float
    total_pnl_pct: float
    equity_value: float
    mutual_fund_value: float
    equity_pct: float
    mutual_fund_pct: float
    concentration_risk: Literal["Low", "Moderate", "High"]
    portfolio_health_score: float
    cap_allocation: Dict[str, float]
    sector_allocation: Dict[str, float]
    action_counts: Dict[str, int]


class PortfolioAnalysisResponse(BaseModel):
    generated_at_utc: str
    summary: PortfolioSummary
    equity_holdings: List[PortfolioHoldingRecommendation]
    coin_mf_holdings: List[PortfolioHoldingRecommendation]
    shift_suggestions: List[ShiftSuggestion]
    verification: VerificationAudit
    freshness: DataFreshness


class KiteStatusResponse(BaseModel):
    configured: bool
    connected: bool
    user_name: Optional[str] = None
    user_id: Optional[str] = None
    api_key_masked: Optional[str] = None
    login_url: Optional[str] = None
    mode_note: str


class AgentEnvironmentStatus(BaseModel):
    claude_cli_available: bool
    codex_cli_available: bool
    claude_path: Optional[str] = None
    codex_path: Optional[str] = None
    active_mode: str
    setup_hint: str
