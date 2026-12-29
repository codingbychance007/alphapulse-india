import { useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  Bot,
  CheckCircle2,
  ExternalLink,
  Newspaper,
  Search,
  ShieldCheck,
  Target,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { StockDeepDiveResponse } from '../types';
import {
  ActionBadge,
  ConfidenceBadge,
  FreshnessBadge,
  ScoreBar,
  StatusIcon,
  VerificationBadge,
  formatCr,
  formatINR,
} from './Badges';

interface DeepDiveScreenProps {
  data: StockDeepDiveResponse | null;
  loading: boolean;
  error: string | null;
  symbol: string;
  quickSymbols: string[];
  onSelectSymbol: (sym: string) => void;
  onBackToScreener: () => void;
}

export function DeepDiveScreen({
  data,
  loading,
  error,
  symbol,
  quickSymbols,
  onSelectSymbol,
  onBackToScreener,
}: DeepDiveScreenProps) {
  const [search, setSearch] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const s = search.trim().toUpperCase();
    if (s) {
      onSelectSymbol(s);
      setSearch('');
    }
  };

  const fmtMetric = (val: number | null | undefined, suffix = '') =>
    val === null || val === undefined || Number.isNaN(val) ? '—' : `${val}${suffix}`;

  if (loading && (!data || data.symbol !== symbol)) {
    return (
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-16">
        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-10 text-center space-y-4 max-w-xl mx-auto">
          <div className="w-12 h-12 rounded-full border-2 border-sky-500/30 border-t-sky-400 animate-spin mx-auto" />
          <h2 className="text-lg font-bold text-white">Running Multi-Agent Deep Dive on {symbol}...</h2>
          <p className="text-xs text-slate-400 leading-relaxed">
            Running Damped Holt-Winters ETS + ARIMA(1,1,1) walk-forward backtests, pulling latest Indian news &
            fundamentals, and executing Quant → Strategist → Risk Challenger → Verifier cross-checks.
          </p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-14 space-y-4 max-w-xl">
        <button
          onClick={onBackToScreener}
          className="inline-flex items-center gap-1.5 text-xs text-sky-400 hover:text-sky-300 cursor-pointer"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Screener
        </button>
        <div className="bg-rose-950/20 border border-rose-500/30 rounded-2xl p-6 space-y-2">
          <h3 className="text-rose-300 font-semibold text-sm">Unable to analyze {symbol}</h3>
          <p className="text-xs text-slate-400">{error}</p>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const posDay = data.technicals.day_change_pct >= 0;
  const chartData = data.forecast.series.map((pt) => ({
    ...pt,
    band80: pt.lower_80 && pt.upper_80 ? [pt.lower_80, pt.upper_80] : undefined,
    band95: pt.lower_95 && pt.upper_95 ? [pt.lower_95, pt.upper_95] : undefined,
  }));

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-6 space-y-6">
      {loading && (
        <div className="bg-sky-500/10 border border-sky-500/30 rounded-xl px-4 py-2.5 text-xs text-sky-300 flex items-center gap-2">
          <span className="w-3.5 h-3.5 rounded-full border-2 border-sky-400/30 border-t-sky-400 animate-spin" />
          <span>Refreshing live metrics, forecast &amp; 4-agent verification for {symbol}...</span>
        </div>
      )}
      {/* Top Bar: Back + Ticker Search + Quick Switch */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex items-center gap-3 flex-wrap">
          <button
            onClick={onBackToScreener}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-800 text-xs text-slate-300 cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Screener
          </button>
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="text-[11px] text-slate-500">Top Picks:</span>
            {quickSymbols.slice(0, 6).map((qs) => (
              <button
                key={qs}
                onClick={() => onSelectSymbol(qs)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold cursor-pointer border transition-colors ${
                  qs === data.symbol
                    ? 'bg-sky-500/20 text-sky-300 border-sky-400/50'
                    : 'bg-slate-900/70 text-slate-400 border-slate-800 hover:text-white'
                }`}
              >
                {qs}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="flex items-center gap-2 w-full md:w-80">
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Switch NSE ticker..."
              className="w-full bg-[#0d1424] border border-slate-800 rounded-xl pl-8 pr-3 py-1.5 text-xs text-white focus:outline-none focus:border-sky-500"
            />
          </div>
          <button
            type="submit"
            className="px-3 py-1.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-bold cursor-pointer"
          >
            Go
          </button>
        </form>
      </div>

      {/* Hero Executive Card */}
      <div className="bg-gradient-to-br from-[#0e1729] to-[#0b1120] border border-slate-800 rounded-2xl p-6 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2.5 flex-wrap">
              <h2 className="text-2xl font-bold text-white">{data.symbol}</h2>
              <span className="text-sm text-slate-400">{data.name}</span>
              <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                {data.cap_category}
              </span>
              <span className="text-[11px] px-2 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/25">
                {data.industry}
              </span>
            </div>
            <div className="flex items-center gap-2.5 flex-wrap pt-1">
              <ActionBadge action={data.action} />
              <VerificationBadge audit={data.verification} />
              <FreshnessBadge freshness={data.freshness} />
            </div>
          </div>

          <div className="flex items-center gap-6 font-mono-num">
            <div>
              <div className="text-[11px] text-slate-400 uppercase">Live LTP</div>
              <div className="text-2xl font-bold text-white">{formatINR(data.technicals.ltp, 2)}</div>
              <div className={`text-xs flex items-center gap-1 ${posDay ? 'text-emerald-400' : 'text-rose-400'}`}>
                {posDay ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                {posDay ? '+' : ''}
                {data.technicals.day_change_pct.toFixed(2)}% today
              </div>
            </div>
            <div className="pl-6 border-l border-slate-800">
              <div className="text-[11px] text-slate-400 uppercase">Composite Score</div>
              <div className="text-2xl font-bold text-emerald-400">{data.composite_score.toFixed(1)}/100</div>
              <div className="text-[11px] text-slate-400">{data.technicals.trend_regime}</div>
            </div>
          </div>
        </div>

        <p className="text-xs sm:text-sm text-slate-300 leading-relaxed bg-slate-950/60 border border-slate-800/80 rounded-xl p-4">
          {data.executive_summary}
        </p>
      </div>

      {/* 4 Key Target / Stop Loss / Confidence / Forecast Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-[#0d1424] border border-emerald-500/25 rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Target Price Range ({data.targets.horizon_label})</span>
            <Target className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="font-mono-num text-xl font-bold text-emerald-300">
            {formatINR(data.targets.target_low)} – {formatINR(data.targets.target_high)}
          </div>
          <div className="text-xs text-slate-300 font-mono-num">
            Base Target: <span className="font-bold text-white">{formatINR(data.targets.target_base)}</span> (
            <span className={data.targets.expected_upside_base_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
              {data.targets.expected_upside_base_pct >= 0 ? '+' : ''}
              {data.targets.expected_upside_base_pct.toFixed(1)}%
            </span>
            )
          </div>
        </div>

        <div className="bg-[#0d1424] border border-rose-500/25 rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Stop Loss Range (ATR + Support)</span>
            <AlertTriangle className="w-4 h-4 text-rose-400" />
          </div>
          <div className="font-mono-num text-xl font-bold text-rose-300">
            {formatINR(data.targets.stop_loss_structural)} – {formatINR(data.targets.stop_loss_tight)}
          </div>
          <div className="text-xs text-slate-300 font-mono-num">
            Avg Risk: <span className="text-rose-400">-{data.targets.stop_loss_risk_pct.toFixed(1)}%</span> · R:R{' '}
            <span className="font-bold text-white">{data.targets.risk_reward_ratio.toFixed(2)}x</span>
          </div>
        </div>

        <div className="bg-[#0d1424] border border-sky-500/25 rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Calibrated Confidence Level</span>
            <ShieldCheck className="w-4 h-4 text-sky-400" />
          </div>
          <div className="flex items-center gap-3">
            <span className="font-mono-num text-2xl font-bold text-white">{data.targets.confidence_score.toFixed(0)}%</span>
            <ConfidenceBadge score={data.targets.confidence_score} tier={data.targets.confidence_tier} />
          </div>
          <div className="text-[11px] text-slate-400">
            Agent consensus: {Math.round(data.verification.consensus_agreement_pct)}% · Verifier adj:{' '}
            <span className="font-mono-num text-slate-200">
              {data.verification.confidence_adjustment >= 0 ? '+' : ''}
              {data.verification.confidence_adjustment} pts
            </span>
          </div>
        </div>

        <div className="bg-[#0d1424] border border-violet-500/25 rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Time-Series Forecast Validation</span>
            <span className="text-[10px] font-semibold text-violet-300">ETS + ARIMA</span>
          </div>
          <div className="font-mono-num text-xl font-bold text-violet-300">
            {formatINR(data.forecast.blended_target_price)} ({data.forecast.expected_return_pct >= 0 ? '+' : ''}
            {data.forecast.expected_return_pct.toFixed(1)}%)
          </div>
          <div className="text-[11px] text-slate-400 font-mono-num">
            Backtest MAPE: <span className="text-slate-200">{data.forecast.backtest_mape_pct.toFixed(1)}%</span> ·
            Agreement: <span className="text-slate-200">{data.forecast.model_agreement_score.toFixed(0)}%</span>
          </div>
        </div>
      </div>

      {/* Interactive Price & Time-Series Forecast Chart */}
      <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold text-white">
              Historical Price + {data.forecast.horizon_months}-Month Statistical Time-Series Forecast
            </h3>
            <p className="text-xs text-slate-400">
              {data.forecast.model_used} · ETS Target {formatINR(data.forecast.ets_target_price)} vs ARIMA Target{' '}
              {formatINR(data.forecast.arima_target_price)} · 80% CI: {formatINR(data.forecast.ci_80_low)} –{' '}
              {formatINR(data.forecast.ci_80_high)}
            </p>
          </div>
          <div className="flex items-center gap-4 text-[11px] text-slate-400">
            <span className="flex items-center gap-1.5">
              <span className="w-3 h-0.5 bg-sky-400 inline-block" /> Actual
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-3 h-0.5 bg-emerald-400 inline-block" /> Forecast
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-3 h-0.5 bg-amber-400 inline-block" /> 50 DMA
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-3 h-2 bg-emerald-500/20 border border-emerald-500/40 inline-block" /> 80% CI
            </span>
          </div>
        </div>

        <div className="h-[340px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 10, right: 20, left: 6, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis
                dataKey="date"
                tick={{ fill: '#94a3b8', fontSize: 10 }}
                tickFormatter={(v: string) => v.slice(2, 7)}
                minTickGap={30}
              />
              <YAxis
                domain={['auto', 'auto']}
                tick={{ fill: '#94a3b8', fontSize: 10 }}
                tickFormatter={(v: number) => `₹${Math.round(v).toLocaleString('en-IN')}`}
                width={74}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0b1120',
                  borderColor: '#334155',
                  borderRadius: '10px',
                  fontSize: '12px',
                }}
                formatter={(value: unknown, name: string) => {
                  if (Array.isArray(value)) {
                    return [`${formatINR(value[0])} – ${formatINR(value[1])}`, name];
                  }
                  return [formatINR(Number(value), 2), name];
                }}
              />
              <Area type="monotone" dataKey="band95" stroke="none" fill="#10b981" fillOpacity={0.08} name="95% CI" />
              <Area type="monotone" dataKey="band80" stroke="none" fill="#10b981" fillOpacity={0.18} name="80% CI" />
              <Line type="monotone" dataKey="dma_50" stroke="#f59e0b" strokeWidth={1.2} dot={false} name="50 DMA" />
              <Line type="monotone" dataKey="dma_200" stroke="#a855f7" strokeWidth={1.2} dot={false} name="200 DMA" />
              <Line type="monotone" dataKey="actual" stroke="#38bdf8" strokeWidth={2.2} dot={false} name="Actual Price" />
              <Line
                type="monotone"
                dataKey="forecast"
                stroke="#34d399"
                strokeWidth={2.4}
                strokeDasharray="6 4"
                dot={false}
                name="Blended Forecast"
              />
              <ReferenceLine
                y={data.targets.target_base}
                ifOverflow="extendDomain"
                stroke="#10b981"
                strokeDasharray="3 3"
                label={{ value: `Base Target ${formatINR(data.targets.target_base)}`, fill: '#34d399', fontSize: 10, position: 'insideTopRight' }}
              />
              <ReferenceLine
                y={data.targets.stop_loss_structural}
                ifOverflow="extendDomain"
                stroke="#f43f5e"
                strokeDasharray="3 3"
                label={{ value: `Structural SL ${formatINR(data.targets.stop_loss_structural)}`, fill: '#fb7185', fontSize: 10, position: 'insideBottomRight' }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Multi-Agent Cross-Check Audit Trail */}
      <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <Bot className="w-5 h-5 text-violet-400" />
            <div>
              <h3 className="text-sm font-bold text-white">Multi-Agent Cross-Check Audit Trail</h3>
              <p className="text-xs text-slate-400">
                Each agent independently audits the numbers, thesis, downside traps, and forecast math.
              </p>
            </div>
          </div>
          <VerificationBadge audit={data.verification} />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5">
          {data.verification.agent_reports.map((rep) => (
            <div
              key={rep.agent_name}
              className="bg-slate-950/70 border border-slate-800 rounded-xl p-4 flex flex-col justify-between space-y-3"
            >
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-bold text-white flex items-center gap-1.5">
                      <StatusIcon status={rep.status} />
                      <span>{rep.agent_name}</span>
                    </div>
                    <div className="text-[10px] text-slate-500 mt-0.5">{rep.provider}</div>
                  </div>
                  <ActionBadge action={rep.stance} />
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">{rep.summary}</p>
                {rep.key_points.length > 0 && (
                  <ul className="space-y-1 text-[11px] text-slate-400 list-disc pl-4">
                    {rep.key_points.map((kp, i) => (
                      <li key={i}>{kp}</li>
                    ))}
                  </ul>
                )}
                {rep.flags.length > 0 && (
                  <div className="space-y-1 pt-1">
                    {rep.flags.map((fl, i) => (
                      <div key={i} className="text-[11px] text-amber-300 bg-amber-500/10 border border-amber-500/20 rounded-md px-2 py-1">
                        {fl}
                      </div>
                    ))}
                  </div>
                )}
              </div>
              <div className="text-[10px] text-slate-500 font-mono-num pt-2 border-t border-slate-800/80 flex justify-between">
                <span>Status: {rep.status}</span>
                <span>{rep.latency_ms} ms</span>
              </div>
            </div>
          ))}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1 text-xs">
          <div className="bg-emerald-950/20 border border-emerald-500/25 rounded-xl p-3.5 space-y-1.5">
            <div className="font-semibold text-emerald-300 flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4" /> Verifier Checks Passed ({data.verification.checks_passed.length})
            </div>
            {data.verification.checks_passed.map((c, i) => (
              <div key={i} className="text-slate-300 text-[11px]">
                • {c}
              </div>
            ))}
          </div>
          <div className="bg-amber-950/15 border border-amber-500/25 rounded-xl p-3.5 space-y-1.5">
            <div className="font-semibold text-amber-300 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4" /> Verifier Cautions / Flags ({data.verification.checks_flagged.length})
            </div>
            {data.verification.checks_flagged.length === 0 ? (
              <div className="text-slate-400 text-[11px]">No flags raised — clean cross-agent consensus.</div>
            ) : (
              data.verification.checks_flagged.map((c, i) => (
                <div key={i} className="text-amber-200/90 text-[11px]">
                  • {c}
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* 5-Pillar Structured Reasoning ("Why Chosen") */}
      <div className="space-y-3">
        <h3 className="text-sm font-bold text-white">Why {data.symbol} Was Rated {data.action} — 5-Pillar Breakdown</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {data.reasoning_pillars.map((pillar) => (
            <div key={pillar.title} className="bg-[#0d1424] border border-slate-800 rounded-2xl p-4 space-y-3">
              <ScoreBar value={pillar.score} label={pillar.title} />
              <div className="text-xs font-semibold text-slate-200">{pillar.verdict}</div>
              <ul className="space-y-1.5 text-[11px] text-slate-400 list-disc pl-4">
                {pillar.details.map((d, i) => (
                  <li key={i}>{d}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>

      {/* Bottom Row: Key Financial Snapshot + Live News & Key Risks */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 bg-[#0d1424] border border-slate-800 rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-bold text-white">Financials & Technical Metrics</h3>
          <div className="grid grid-cols-2 gap-2.5 text-xs font-mono-num">
            {[
              ['Market Cap', formatCr(data.fundamentals.market_cap_cr)],
              ['Trailing / Fwd PE', `${fmtMetric(data.fundamentals.pe_ratio, 'x')} / ${fmtMetric(data.fundamentals.forward_pe, 'x')}`],
              ['ROE / Op Margin', `${fmtMetric(data.fundamentals.roe_pct, '%')} / ${fmtMetric(data.fundamentals.operating_margin_pct, '%')}`],
              ['Rev / Earn Growth', `${fmtMetric(data.fundamentals.revenue_growth_pct, '%')} / ${fmtMetric(data.fundamentals.earnings_growth_pct, '%')}`],
              ['Debt / Equity', fmtMetric(data.fundamentals.debt_to_equity, 'x')],
              ['Dividend Yield', fmtMetric(data.fundamentals.dividend_yield_pct, '%')],
              ['RSI (14) / ATR%', `${fmtMetric(data.technicals.rsi_14)} / ${fmtMetric(data.technicals.atr_pct, '%')}`],
              ['52W High / Low', `${formatINR(data.technicals.high_52w)} / ${formatINR(data.technicals.low_52w)}`],
              ['1M / 3M Return', `${fmtMetric(data.technicals.return_1m_pct, '%')} / ${fmtMetric(data.technicals.return_3m_pct, '%')}`],
              ['6M / 1Y Return', `${fmtMetric(data.technicals.return_6m_pct, '%')} / ${fmtMetric(data.technicals.return_1y_pct, '%')}`],
            ].map(([k, v]) => (
              <div key={k} className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800/80">
                <div className="text-[10px] text-slate-500 font-sans">{k}</div>
                <div className="text-slate-100 font-semibold mt-0.5">{v}</div>
              </div>
            ))}
          </div>

          <div className="pt-2 space-y-1.5">
            <div className="text-xs font-semibold text-rose-300">Key Risks to Monitor</div>
            {data.key_risks.map((r, i) => (
              <div key={i} className="text-[11px] text-slate-300 flex items-start gap-1.5">
                <span className="text-rose-400 mt-0.5">•</span>
                <span>{r}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-7 bg-[#0d1424] border border-slate-800 rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Newspaper className="w-4 h-4 text-sky-400" />
              <h3 className="text-sm font-bold text-white">Latest Indian Market News & Catalysts</h3>
            </div>
            <span className="text-xs font-mono-num text-slate-400">
              Avg Sentiment: {data.news_sentiment_score >= 0 ? '+' : ''}
              {data.news_sentiment_score.toFixed(2)}
            </span>
          </div>
          {data.news.length === 0 ? (
            <div className="text-xs text-slate-400 py-8 text-center">No recent headlines returned for {data.symbol}.</div>
          ) : (
            <div className="space-y-2.5">
              {data.news.map((item, idx) => (
                <a
                  key={idx}
                  href={item.url || '#'}
                  target="_blank"
                  rel="noreferrer"
                  className="block p-3 rounded-xl bg-slate-950/70 hover:bg-slate-900 border border-slate-800/80 transition-colors"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="text-xs font-medium text-slate-100 leading-snug">{item.title}</div>
                    <ExternalLink className="w-3.5 h-3.5 text-slate-500 shrink-0 mt-0.5" />
                  </div>
                  <div className="flex items-center gap-2 mt-2 text-[10px]">
                    <span
                      className={`px-1.5 py-0.5 rounded font-semibold ${
                        item.sentiment_label === 'Positive'
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : item.sentiment_label === 'Negative'
                          ? 'bg-rose-500/15 text-rose-300'
                          : 'bg-slate-800 text-slate-300'
                      }`}
                    >
                      {item.sentiment_label}
                    </span>
                    {item.catalyst_tag && (
                      <span className="px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300">{item.catalyst_tag}</span>
                    )}
                    <span className="text-slate-400">{item.source}</span>
                    <span className="text-slate-500">· {new Date(item.published_at).toLocaleDateString('en-IN')}</span>
                  </div>
                </a>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
