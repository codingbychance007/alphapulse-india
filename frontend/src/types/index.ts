export type CapCategory = 'Large Cap' | 'Mid Cap' | 'Small Cap';
export type RecommendationAction = 'STRONG BUY' | 'BUY' | 'HOLD' | 'ACCUMULATE' | 'TRIM' | 'SELL';
export type ConfidenceTier = 'High' | 'Medium' | 'Low';
export type FreshnessStatus = 'LIVE' | 'FRESH' | 'AGING' | 'STALE' | 'DEMO';

export interface DataFreshness {
  as_of_utc: string;
  age_seconds: number;
  status: FreshnessStatus;
  source: string;
  note: string;
}

export interface MacroIndicator {
  symbol: string;
  name: string;
  value: number | null;
  change_pct: number | null;
  trend: 'Bullish' | 'Neutral' | 'Bearish' | 'Elevated';
  impact_note: string;
}

export interface SectorTrend {
  industry: string;
  return_1m_pct: number;
  return_3m_pct: number;
  relative_strength_vs_nifty: number;
  regime: 'Leading' | 'Improving' | 'Weakening' | 'Lagging';
  breadth_pct: number;
}

export interface MacroSnapshot {
  indicators: MacroIndicator[];
  sector_trends: SectorTrend[];
  market_regime: string;
  macro_summary: string;
  freshness: DataFreshness;
}

export interface NewsItem {
  title: string;
  source: string;
  published_at: string;
  url: string;
  sentiment_score: number;
  sentiment_label: 'Positive' | 'Neutral' | 'Negative';
  catalyst_tag: string | null;
}

export interface FundamentalMetrics {
  market_cap_cr: number | null;
  pe_ratio: number | null;
  forward_pe: number | null;
  pb_ratio: number | null;
  roe_pct: number | null;
  roa_pct: number | null;
  debt_to_equity: number | null;
  revenue_growth_pct: number | null;
  earnings_growth_pct: number | null;
  operating_margin_pct: number | null;
  dividend_yield_pct: number | null;
  free_cash_flow_cr: number | null;
  promoter_or_insider_pct: number | null;
  beta: number | null;
  fundamental_score: number;
  valuation_label: string;
  highlights: string[];
  red_flags: string[];
}

export interface TechnicalMetrics {
  ltp: number;
  prev_close: number;
  day_change_pct: number;
  dma_50: number | null;
  dma_200: number | null;
  rsi_14: number | null;
  macd: number | null;
  macd_signal: number | null;
  atr_14: number | null;
  atr_pct: number | null;
  high_52w: number | null;
  low_52w: number | null;
  pct_from_52w_high: number | null;
  return_1m_pct: number | null;
  return_3m_pct: number | null;
  return_6m_pct: number | null;
  return_1y_pct: number | null;
  volume_ratio_20d: number | null;
  relative_strength_vs_nifty_3m: number | null;
  trend_regime: string;
  technical_score: number;
}

export interface ForecastPoint {
  date: string;
  actual?: number | null;
  dma_50?: number | null;
  dma_200?: number | null;
  forecast?: number | null;
  lower_80?: number | null;
  upper_80?: number | null;
  lower_95?: number | null;
  upper_95?: number | null;
}

export interface TimeSeriesForecast {
  horizon_months: number;
  model_used: string;
  ets_target_price: number;
  arima_target_price: number;
  blended_target_price: number;
  expected_return_pct: number;
  ci_80_low: number;
  ci_80_high: number;
  ci_95_low: number;
  ci_95_high: number;
  backtest_mape_pct: number;
  backtest_directional_accuracy_pct: number;
  model_agreement_score: number;
  forecast_score: number;
  series: ForecastPoint[];
}

export interface PriceTargets {
  horizon_label: string;
  target_low: number;
  target_base: number;
  target_high: number;
  expected_upside_low_pct: number;
  expected_upside_base_pct: number;
  expected_upside_high_pct: number;
  stop_loss_tight: number;
  stop_loss_structural: number;
  stop_loss_risk_pct: number;
  risk_reward_ratio: number;
  confidence_score: number;
  confidence_tier: ConfidenceTier;
}

export interface AgentCheckReport {
  agent_name: string;
  provider: string;
  role: string;
  status: 'VERIFIED' | 'CAUTION' | 'CONFLICT' | 'FALLBACK';
  stance: string;
  summary: string;
  key_points: string[];
  flags: string[];
  latency_ms: number;
}

export interface VerificationAudit {
  overall_status: 'VERIFIED' | 'VERIFIED_WITH_CAUTIONS' | 'NEEDS_REVIEW';
  consensus_agreement_pct: number;
  confidence_adjustment: number;
  checks_passed: string[];
  checks_flagged: string[];
  final_verdict: string;
  agent_reports: AgentCheckReport[];
}

export interface ScreenerStockCard {
  symbol: string;
  yf_symbol: string;
  name: string;
  industry: string;
  cap_category: CapCategory;
  ltp: number;
  day_change_pct: number;
  market_cap_cr: number | null;
  pe_ratio: number | null;
  roe_pct: number | null;
  revenue_growth_pct: number | null;
  composite_score: number;
  fundamental_score: number;
  technical_score: number;
  forecast_score: number;
  macro_micro_score: number;
  news_score: number;
  action: RecommendationAction;
  target_low: number;
  target_high: number;
  expected_upside_pct: number;
  stop_loss_low: number;
  stop_loss_high: number;
  risk_reward_ratio: number;
  confidence_score: number;
  confidence_tier: ConfidenceTier;
  forecast_model: string;
  news_sentiment_label: 'Positive' | 'Neutral' | 'Negative';
  headline_preview: string;
  one_line_thesis: string;
  freshness: DataFreshness;
}

export interface ScreenerResponse {
  generated_at_utc: string;
  horizon_months: number;
  total_universe_scanned: number;
  top_10_overall: ScreenerStockCard[];
  top_10_by_cap: Record<string, ScreenerStockCard[]>;
  top_10_by_industry: Record<string, ScreenerStockCard[]>;
  industries: string[];
  macro: MacroSnapshot;
  freshness: DataFreshness;
}

export interface ReasoningPillar {
  title: string;
  score: number;
  verdict: string;
  details: string[];
}

export interface StockDeepDiveResponse {
  symbol: string;
  yf_symbol: string;
  name: string;
  industry: string;
  cap_category: CapCategory;
  action: RecommendationAction;
  composite_score: number;
  executive_summary: string;
  targets: PriceTargets;
  fundamentals: FundamentalMetrics;
  technicals: TechnicalMetrics;
  forecast: TimeSeriesForecast;
  macro_context: MacroSnapshot;
  news: NewsItem[];
  news_sentiment_score: number;
  reasoning_pillars: ReasoningPillar[];
  key_risks: string[];
  verification: VerificationAudit;
  freshness: DataFreshness;
}

export interface PortfolioHoldingRecommendation {
  instrument_type: 'EQUITY' | 'MUTUAL_FUND';
  source_platform: 'Kite' | 'Coin';
  symbol: string;
  name: string;
  industry_or_category: string;
  cap_category: string;
  quantity: number;
  avg_price: number;
  ltp: number;
  invested_value: number;
  current_value: number;
  pnl_abs: number;
  pnl_pct: number;
  weight_pct: number;
  composite_score: number;
  action: 'HOLD' | 'ACCUMULATE' | 'TRIM' | 'SELL';
  confidence_score: number;
  confidence_tier: ConfidenceTier;
  target_low: number | null;
  target_high: number | null;
  stop_loss_low: number | null;
  stop_loss_high: number | null;
  reasoning: string[];
  risk_flags: string[];
  tax_note: string;
}

export interface ShiftSuggestion {
  priority: 'HIGH' | 'MEDIUM' | 'LOW';
  shift_type: 'EQUITY_TO_EQUITY' | 'MF_TO_MF';
  from_symbol: string;
  from_name: string;
  from_platform: 'Kite' | 'Coin';
  suggested_trim_pct: number;
  estimated_capital_inr: number;
  to_symbol: string;
  to_name: string;
  to_platform: 'Kite' | 'Coin';
  to_industry: string;
  to_cap_category: string;
  rationale: string;
  score_improvement: number;
  diversification_impact: string;
}

export interface PortfolioSummary {
  data_mode: 'LIVE_KITE_COIN' | 'CSV_UPLOAD' | 'DEMO_PORTFOLIO';
  total_invested: number;
  total_current_value: number;
  total_pnl_abs: number;
  total_pnl_pct: number;
  equity_value: number;
  mutual_fund_value: number;
  equity_pct: number;
  mutual_fund_pct: number;
  concentration_risk: 'Low' | 'Moderate' | 'High';
  portfolio_health_score: number;
  cap_allocation: Record<string, number>;
  sector_allocation: Record<string, number>;
  action_counts: Record<string, number>;
}

export interface PortfolioAnalysisResponse {
  generated_at_utc: string;
  summary: PortfolioSummary;
  equity_holdings: PortfolioHoldingRecommendation[];
  coin_mf_holdings: PortfolioHoldingRecommendation[];
  shift_suggestions: ShiftSuggestion[];
  verification: VerificationAudit;
  freshness: DataFreshness;
}

export interface KiteStatusResponse {
  configured: boolean;
  connected: boolean;
  user_name: string | null;
  user_id: string | null;
  api_key_masked: string | null;
  login_url: string | null;
  mode_note: string;
}

export interface AgentEnvironmentStatus {
  claude_cli_available: boolean;
  codex_cli_available: boolean;
  claude_path: string | null;
  codex_path: string | null;
  active_mode: string;
  setup_hint: string;
}
