import { useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  ArrowRightLeft,
  Bot,
  Briefcase,
  Coins,
  Link2,
  PieChart as PieIcon,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { KiteStatusResponse, PortfolioAnalysisResponse, PortfolioHoldingRecommendation } from '../types';
import {
  ActionBadge,
  ConfidenceBadge,
  StatusIcon,
  VerificationBadge,
  formatINR,
} from './Badges';

interface PortfolioScreenProps {
  data: PortfolioAnalysisResponse | null;
  kiteStatus?: KiteStatusResponse;
  loading: boolean;
  error: string | null;
  onSelectStock: (symbol: string) => void;
  onOpenKiteModal: () => void;
  onRetry: () => void;
}

const PIE_COLORS = ['#10b981', '#38bdf8', '#a855f7', '#f59e0b', '#fb7185', '#64748b'];

export function PortfolioScreen({
  data,
  kiteStatus,
  loading,
  error,
  onSelectStock,
  onOpenKiteModal,
  onRetry,
}: PortfolioScreenProps) {
  const [holdingTab, setHoldingTab] = useState<'kite' | 'coin'>('kite');

  if (loading && !data) {
    return (
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-16">
        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-10 text-center space-y-4 max-w-xl mx-auto">
          <div className="w-12 h-12 rounded-full border-2 border-violet-500/30 border-t-violet-400 animate-spin mx-auto" />
          <h2 className="text-lg font-bold text-white">Auditing Kite Equities & Coin Mutual Funds...</h2>
          <p className="text-xs text-slate-400">
            Valuing holdings at live NSE prices & AMFI NAVs, evaluating Hold/Trim/Sell signals, and generating
            cross-checked capital shift pairs.
          </p>
        </div>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-16 text-center space-y-3">
        <p className="text-rose-300 font-semibold">{error}</p>
        <button onClick={onRetry} className="px-4 py-2 rounded-lg bg-violet-500 text-white text-xs font-semibold cursor-pointer">
          Retry Portfolio Audit
        </button>
      </div>
    );
  }

  if (!data) return null;

  const { summary } = data;
  const posPnl = summary.total_pnl_abs >= 0;

  const capChartData = Object.entries(summary.cap_allocation).map(([name, value]) => ({ name, value }));
  const sectorChartData = Object.entries(summary.sector_allocation).map(([name, value]) => ({
    name: name.replace('Banking & Financial Services', 'Banking & Fin').replace('Information Technology', 'IT').replace('Capital Goods & Infra', 'Cap Goods'),
    value,
  }));

  const activeHoldings: PortfolioHoldingRecommendation[] =
    holdingTab === 'kite' ? data.equity_holdings : data.coin_mf_holdings;

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-6 space-y-6">
      {error && (
        <div className="bg-rose-950/30 border border-rose-500/35 rounded-xl px-4 py-2.5 text-xs text-rose-300 flex items-center justify-between gap-3">
          <span>Portfolio refresh failed (showing last synced audit): {error}</span>
          <button onClick={onRetry} className="underline font-semibold cursor-pointer">
            Retry
          </button>
        </div>
      )}
      {/* Header & Data Mode Banner */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Briefcase className="w-4 h-4 text-violet-400" />
            <span className="text-xs font-semibold uppercase tracking-wider text-violet-400">
              Screen 3 · Zerodha Kite & Coin Portfolio Advisor
            </span>
          </div>
          <h2 className="text-2xl font-bold text-white mt-0.5">
            Hold / Trim / Sell Recommendations & Smart Capital Shifting
          </h2>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <span
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold border ${
              summary.data_mode === 'LIVE_KITE_COIN'
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
                : summary.data_mode === 'CSV_UPLOAD'
                ? 'bg-sky-500/15 text-sky-300 border-sky-500/40'
                : 'bg-amber-500/15 text-amber-300 border-amber-500/35'
            }`}
          >
            {summary.data_mode === 'LIVE_KITE_COIN'
              ? 'Live Zerodha Kite + Coin Connected'
              : summary.data_mode === 'CSV_UPLOAD'
              ? 'Zerodha CSV Loaded + Live NSE Prices'
              : 'Demo Kite + Coin Holdings (Live NSE & AMFI Prices)'}
          </span>
          <button
            onClick={onOpenKiteModal}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-violet-500 hover:bg-violet-400 text-white text-xs font-semibold cursor-pointer transition-colors"
          >
            <Link2 className="w-3.5 h-3.5" />
            <span>{summary.data_mode === 'LIVE_KITE_COIN' ? 'Manage Kite' : 'Connect Live Kite / Upload CSV'}</span>
          </button>
        </div>
      </div>

      {/* Prominent Warning Banner When Showing Sample Demo Data (e.g. Daily Kite Token Expired) */}
      {summary.data_mode === 'DEMO_PORTFOLIO' && (
        <div className="bg-amber-500/15 border border-amber-400/50 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-amber-300 shrink-0 mt-0.5" />
            <div className="space-y-0.5">
              <div className="text-sm font-bold text-amber-200">
                {kiteStatus?.configured
                  ? 'Zerodha Kite Daily Session Expired — Showing Sample Demo Portfolio (NOT Your Real Holdings)'
                  : 'Showing Sample Demo Portfolio (NOT Your Real Holdings)'}
              </div>
              <p className="text-xs text-amber-100/80">
                {kiteStatus?.configured
                  ? 'Zerodha automatically expires Kite Connect access tokens every morning at 6:00 AM IST. Re-authenticate via Zerodha OAuth to pull your real Kite equities & Coin mutual funds.'
                  : 'Connect your Zerodha Kite account or upload a Zerodha Console CSV to analyze your actual holdings.'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {kiteStatus?.login_url && (
              <a
                href={kiteStatus.login_url}
                target="_blank"
                rel="noreferrer"
                className="px-3.5 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 text-xs font-bold transition-colors"
              >
                Re-Login to Zerodha Kite
              </a>
            )}
            <button
              onClick={onOpenKiteModal}
              className="px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-amber-400/40 text-amber-200 text-xs font-semibold cursor-pointer"
            >
              Open Kite Setup
            </button>
          </div>
        </div>
      )}

      {/* 4 KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-4 space-y-1">
          <div className="text-xs text-slate-400">Total Portfolio Value (Kite + Coin)</div>
          <div className="font-mono-num text-2xl font-bold text-white">{formatINR(summary.total_current_value)}</div>
          <div className="text-[11px] text-slate-400 font-mono-num">
            Invested: {formatINR(summary.total_invested)} · Kite {summary.equity_pct}% / Coin {summary.mutual_fund_pct}%
          </div>
        </div>

        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-4 space-y-1">
          <div className="text-xs text-slate-400">Unrealized P&amp;L (Live Valued)</div>
          <div className={`font-mono-num text-2xl font-bold flex items-center gap-1.5 ${posPnl ? 'text-emerald-400' : 'text-rose-400'}`}>
            {posPnl ? <TrendingUp className="w-5 h-5" /> : <TrendingDown className="w-5 h-5" />}
            {posPnl ? '+' : ''}
            {formatINR(summary.total_pnl_abs)}
          </div>
          <div className={`text-xs font-mono-num ${posPnl ? 'text-emerald-300' : 'text-rose-300'}`}>
            {posPnl ? '+' : ''}
            {summary.total_pnl_pct.toFixed(2)}% overall return
          </div>
        </div>

        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-4 space-y-1">
          <div className="text-xs text-slate-400">Portfolio Quality &amp; Concentration</div>
          <div className="font-mono-num text-2xl font-bold text-sky-400">{summary.portfolio_health_score.toFixed(1)}/100</div>
          <div className="text-xs text-slate-400">
            Sector Concentration Risk:{' '}
            <span
              className={`font-semibold ${
                summary.concentration_risk === 'Low'
                  ? 'text-emerald-400'
                  : summary.concentration_risk === 'Moderate'
                  ? 'text-amber-300'
                  : 'text-rose-400'
              }`}
            >
              {summary.concentration_risk}
            </span>
          </div>
        </div>

        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-4 space-y-2">
          <div className="text-xs text-slate-400">Recommended Actions</div>
          <div className="grid grid-cols-4 gap-1.5 text-center font-mono-num">
            {[
              ['ADD', summary.action_counts.ACCUMULATE || 0, 'text-sky-300 bg-sky-500/15'],
              ['HOLD', summary.action_counts.HOLD || 0, 'text-amber-300 bg-amber-500/15'],
              ['TRIM', summary.action_counts.TRIM || 0, 'text-orange-300 bg-orange-500/15'],
              ['SELL', summary.action_counts.SELL || 0, 'text-rose-300 bg-rose-500/15'],
            ].map(([lbl, cnt, cls]) => (
              <div key={String(lbl)} className={`rounded-lg py-1.5 ${cls}`}>
                <div className="text-sm font-bold">{cnt}</div>
                <div className="text-[9px] font-sans font-semibold">{lbl}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Capital Shifting / Rebalancing Suggestions */}
      <div className="bg-gradient-to-br from-[#12162b] to-[#0c1222] border border-violet-500/30 rounded-2xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <ArrowRightLeft className="w-5 h-5 text-violet-400" />
            <div>
              <h3 className="text-sm font-bold text-white">Suggested Capital Shifts (Risk-Bucket Preserving)</h3>
              <p className="text-xs text-slate-400">
                Kite direct equities rotate only into higher-conviction direct equities; Coin mutual funds switch only into better, lower-cost diversified Coin mutual funds.
              </p>
            </div>
          </div>
          <VerificationBadge audit={data.verification} />
        </div>

        {data.shift_suggestions.length === 0 ? (
          <div className="text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/25 rounded-xl p-4">
            No urgent rebalancing shifts needed — your current Kite &amp; Coin allocations are well-aligned.
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            {data.shift_suggestions.map((s, idx) => (
              <div
                key={idx}
                className="bg-slate-950/75 border border-slate-800 rounded-xl p-4 space-y-3 hover:border-violet-500/40 transition-colors"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        s.priority === 'HIGH'
                          ? 'bg-rose-500/20 text-rose-300 border border-rose-500/35'
                          : 'bg-amber-500/20 text-amber-300 border border-amber-500/35'
                      }`}
                    >
                      {s.priority} PRIORITY
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${
                        s.shift_type === 'MF_TO_MF'
                          ? 'bg-violet-500/15 text-violet-300 border-violet-500/35'
                          : 'bg-sky-500/15 text-sky-300 border-sky-500/35'
                      }`}
                    >
                      {s.shift_type === 'MF_TO_MF' ? 'Coin MF → Coin MF' : 'Kite Equity → Kite Equity'}
                    </span>
                  </div>
                  <span className="font-mono-num text-xs text-emerald-400 font-semibold">
                    +{s.score_improvement.toFixed(1)} Quality Score Delta
                  </span>
                </div>

                <div className="flex items-center gap-3 bg-slate-900/90 rounded-xl p-3">
                  <div className="flex-1 min-w-0">
                    <div className="text-[10px] text-rose-400 font-semibold uppercase">
                      Trim {s.suggested_trim_pct}% · {s.from_platform}
                    </div>
                    <div className="text-sm font-bold text-white truncate" title={s.from_name}>
                      {s.from_platform === 'Coin' ? s.from_name : s.from_symbol}
                    </div>
                    <div className="text-[11px] text-slate-400 font-mono-num">
                      ~{formatINR(s.estimated_capital_inr)} freed
                    </div>
                  </div>
                  <ArrowRight className="w-5 h-5 text-violet-400 shrink-0" />
                  {s.to_platform === 'Kite' ? (
                    <button
                      onClick={() => onSelectStock(s.to_symbol)}
                      className="flex-1 min-w-0 text-left group cursor-pointer"
                    >
                      <div className="text-[10px] text-emerald-400 font-semibold uppercase">Shift Into · Kite</div>
                      <div className="text-sm font-bold text-emerald-300 group-hover:underline truncate">
                        {s.to_symbol}
                      </div>
                      <div className="text-[11px] text-slate-400 truncate">
                        {s.to_industry} · {s.to_cap_category}
                      </div>
                    </button>
                  ) : (
                    <div className="flex-1 min-w-0 text-left">
                      <div className="text-[10px] text-violet-300 font-semibold uppercase">Switch Into · Coin MF</div>
                      <div className="text-sm font-bold text-emerald-300 truncate" title={s.to_name}>
                        {s.to_name}
                      </div>
                      <div className="text-[11px] text-slate-400 truncate">
                        {s.to_industry} · {s.to_cap_category}
                      </div>
                    </div>
                  )}
                </div>

                <p className="text-xs text-slate-300 leading-relaxed">{s.rationale}</p>
                <p className="text-[11px] text-sky-300/90">{s.diversification_impact}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Allocation Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-5">
          <div className="flex items-center gap-2 mb-3">
            <PieIcon className="w-4 h-4 text-sky-400" />
            <h3 className="text-sm font-bold text-white">Market Cap Mix (Kite + Coin)</h3>
          </div>
          <div className="h-56 flex items-center">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={capChartData} dataKey="value" nameKey="name" innerRadius={52} outerRadius={82} paddingAngle={3}>
                  {capChartData.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#0b1120', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                  formatter={(v: unknown) => [`${v}%`, 'Allocation']}
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="space-y-2 pr-4 min-w-[155px] text-xs">
              {capChartData.map((entry, i) => (
                <div key={entry.name} className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 text-slate-300">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: PIE_COLORS[i % PIE_COLORS.length] }} />
                    {entry.name}
                  </span>
                  <span className="font-mono-num font-semibold text-white">{entry.value}%</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-5">
          <h3 className="text-sm font-bold text-white mb-3">Direct Equity Sector Allocation (%)</h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sectorChartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 10 }} unit="%" />
                <YAxis type="category" dataKey="name" width={110} tick={{ fill: '#cbd5e1', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0b1120', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                  formatter={(v: unknown) => [`${v}%`, 'Equity Weight']}
                />
                <Bar dataKey="value" fill="#38bdf8" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Kite Equities vs Coin Mutual Funds Holdings Table */}
      <div className="bg-[#0d1424] border border-slate-800 rounded-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="inline-flex bg-slate-900 border border-slate-800 rounded-xl p-1">
            <button
              onClick={() => setHoldingTab('kite')}
              className={`flex items-center gap-2 px-4 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
                holdingTab === 'kite' ? 'bg-sky-500 text-slate-950' : 'text-slate-300 hover:text-white'
              }`}
            >
              <Briefcase className="w-3.5 h-3.5" />
              <span>Kite Equities ({data.equity_holdings.length})</span>
            </button>
            <button
              onClick={() => setHoldingTab('coin')}
              className={`flex items-center gap-2 px-4 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
                holdingTab === 'coin' ? 'bg-violet-500 text-white' : 'text-slate-300 hover:text-white'
              }`}
            >
              <Coins className="w-3.5 h-3.5" />
              <span>Coin Mutual Funds ({data.coin_mf_holdings.length})</span>
            </button>
          </div>
          <span className="text-xs text-slate-400">
            {holdingTab === 'kite'
              ? 'Click any Kite equity row to open full 4-Agent Deep Dive & Forecast'
              : 'Evaluated on trailing AMFI alpha vs NIFTY, expense ratio & overlap with Kite direct stocks'}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-800 bg-[#090f1d] text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <th className="py-3 px-4">Holding</th>
                <th className="py-3 px-4 text-right">Qty / Avg</th>
                <th className="py-3 px-4 text-right">Live Value &amp; Weight</th>
                <th className="py-3 px-4 text-right">P&amp;L</th>
                <th className="py-3 px-4">Recommendation</th>
                <th className="py-3 px-4">Target / Stop Loss</th>
                <th className="py-3 px-4">Reasoning, Flags &amp; Tax</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 text-xs">
              {activeHoldings.map((h) => {
                const pos = h.pnl_abs >= 0;
                return (
                  <tr
                    key={`${h.source_platform}-${h.symbol}`}
                    onClick={() => h.instrument_type === 'EQUITY' && onSelectStock(h.symbol)}
                    className={`hover:bg-slate-800/35 transition-colors ${
                      h.instrument_type === 'EQUITY' ? 'cursor-pointer' : ''
                    }`}
                  >
                    <td className="py-4 px-4">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-white text-sm">{h.instrument_type === 'EQUITY' ? h.symbol : h.name}</span>
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        {h.instrument_type === 'EQUITY' ? h.name : h.symbol}
                      </div>
                      <div className="text-[10px] text-sky-400 mt-0.5">
                        {h.industry_or_category} · {h.cap_category}
                      </div>
                    </td>

                    <td className="py-4 px-4 text-right font-mono-num">
                      <div className="text-slate-200">{h.quantity.toLocaleString('en-IN')}</div>
                      <div className="text-[11px] text-slate-400">Avg {formatINR(h.avg_price, 2)}</div>
                      <div className="text-[11px] text-slate-300">LTP {formatINR(h.ltp, 2)}</div>
                    </td>

                    <td className="py-4 px-4 text-right font-mono-num">
                      <div className="font-bold text-white">{formatINR(h.current_value)}</div>
                      <div className="text-[11px] text-slate-400">{h.weight_pct.toFixed(1)}% of book</div>
                    </td>

                    <td className="py-4 px-4 text-right font-mono-num">
                      <div className={`font-semibold ${pos ? 'text-emerald-400' : 'text-rose-400'}`}>
                        {pos ? '+' : ''}
                        {formatINR(h.pnl_abs)}
                      </div>
                      <div className={`text-[11px] ${pos ? 'text-emerald-300' : 'text-rose-300'}`}>
                        {pos ? '+' : ''}
                        {h.pnl_pct.toFixed(1)}%
                      </div>
                    </td>

                    <td className="py-4 px-4 space-y-1.5">
                      <div>
                        <ActionBadge action={h.action} />
                      </div>
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono-num text-[11px] text-slate-300">Score {h.composite_score.toFixed(0)}</span>
                        <ConfidenceBadge score={h.confidence_score} tier={h.confidence_tier} />
                      </div>
                    </td>

                    <td className="py-4 px-4 font-mono-num text-[11px]">
                      {h.target_low && h.target_high && (
                        <div className="text-emerald-300">
                          Tgt: {formatINR(h.target_low)}–{formatINR(h.target_high)}
                        </div>
                      )}
                      {h.stop_loss_low && h.stop_loss_high ? (
                        <div className="text-rose-300 mt-0.5">
                          SL: {formatINR(h.stop_loss_low)}–{formatINR(h.stop_loss_high)}
                        </div>
                      ) : (
                        <div className="text-slate-500 mt-0.5">SIP / Review quarterly</div>
                      )}
                    </td>

                    <td className="py-4 px-4 max-w-[340px] space-y-1.5">
                      {h.reasoning.map((r, i) => (
                        <div key={i} className="text-[11px] text-slate-300">
                          • {r}
                        </div>
                      ))}
                      {h.risk_flags.map((rf, i) => (
                        <div key={i} className="text-[11px] text-amber-300 flex items-start gap-1">
                          <AlertTriangle className="w-3 h-3 shrink-0 mt-0.5" />
                          <span>{rf}</span>
                        </div>
                      ))}
                      {h.tax_note && <div className="text-[10px] text-slate-500">{h.tax_note}</div>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Portfolio Verification Audit Trail */}
      <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-5 space-y-3">
        <div className="flex items-center gap-2">
          <Bot className="w-4 h-4 text-violet-400" />
          <h3 className="text-sm font-bold text-white">Portfolio Multi-Agent Verification Log</h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {data.verification.agent_reports.map((rep) => (
            <div key={rep.agent_name} className="bg-slate-950/70 border border-slate-800 rounded-xl p-3.5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-white flex items-center gap-1.5">
                  <StatusIcon status={rep.status} />
                  {rep.agent_name}
                </span>
                <span className="text-[10px] font-semibold text-sky-300">{rep.stance}</span>
              </div>
              <p className="text-[11px] text-slate-300 leading-relaxed">{rep.summary}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
