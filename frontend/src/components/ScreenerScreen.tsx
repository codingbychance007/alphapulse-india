import { useMemo, useState } from 'react';
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  Filter,
  Flame,
  Newspaper,
  Search,
  Sparkles,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import type { ScreenerResponse, ScreenerStockCard } from '../types';
import { ActionBadge, ConfidenceBadge, formatCr, formatINR } from './Badges';

interface ScreenerScreenProps {
  data: ScreenerResponse | null;
  loading: boolean;
  error: string | null;
  onSelectStock: (symbol: string) => void;
  onRetry: () => void;
}

type ScreenerMode = 'overall' | 'cap' | 'industry';

export function ScreenerScreen({
  data,
  loading,
  error,
  onSelectStock,
  onRetry,
}: ScreenerScreenProps) {
  const [mode, setMode] = useState<ScreenerMode>('overall');
  const [selectedCap, setSelectedCap] = useState<string>('Large Cap');
  const [selectedIndustry, setSelectedIndustry] = useState<string>('Banking & Financial Services');
  const [searchInput, setSearchInput] = useState('');
  const [sortBy, setSortBy] = useState<'composite_score' | 'expected_upside_pct' | 'confidence_score' | 'risk_reward_ratio'>('composite_score');

  const activeRows: ScreenerStockCard[] = useMemo(() => {
    if (!data) return [];
    let rows: ScreenerStockCard[] = [];
    if (mode === 'overall') {
      rows = data.top_10_overall;
    } else if (mode === 'cap') {
      rows = data.top_10_by_cap[selectedCap] || [];
    } else {
      rows = data.top_10_by_industry[selectedIndustry] || [];
    }
    return [...rows].sort((a, b) => (b[sortBy] ?? 0) - (a[sortBy] ?? 0));
  }, [data, mode, selectedCap, selectedIndustry, sortBy]);

  const handleQuickAnalyze = (e: React.FormEvent) => {
    e.preventDefault();
    const sym = searchInput.trim().toUpperCase();
    if (sym) {
      onSelectStock(sym);
      setSearchInput('');
    }
  };

  if (loading && !data) {
    return (
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-16">
        <div className="bg-[#0d1424] border border-slate-800 rounded-2xl p-10 text-center space-y-4 max-w-xl mx-auto">
          <div className="w-12 h-12 rounded-full border-2 border-emerald-500/30 border-t-emerald-400 animate-spin mx-auto" />
          <h2 className="text-lg font-bold text-white">Scanning Live NSE Universe...</h2>
          <p className="text-xs text-slate-400 leading-relaxed">
            Fetching live quotes, fundamentals, macro & sector rotation trends, running Damped ETS + ARIMA time-series
            forecasts, and scoring current Indian market news across 70+ liquid stocks. First run takes ~15–25 seconds;
            subsequent views are instant.
          </p>
        </div>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-16">
        <div className="bg-rose-950/20 border border-rose-500/30 rounded-2xl p-8 text-center max-w-lg mx-auto space-y-3">
          <p className="text-rose-300 font-semibold">Failed to load live screener data</p>
          <p className="text-xs text-slate-400">{error}</p>
          <button
            onClick={onRetry}
            className="px-4 py-2 rounded-lg bg-emerald-500 text-slate-950 text-xs font-semibold cursor-pointer"
          >
            Retry Live Scan
          </button>
        </div>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-6 space-y-6">
      {error && (
        <div className="bg-rose-950/30 border border-rose-500/35 rounded-xl px-4 py-2.5 text-xs text-rose-300 flex items-center justify-between gap-3">
          <span>Refresh failed (showing last synced snapshot): {error}</span>
          <button onClick={onRetry} className="underline font-semibold cursor-pointer">
            Retry
          </button>
        </div>
      )}
      {/* Top Hero Row: Title + Quick Search Any NSE Ticker */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-emerald-400" />
            <span className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
              Screen 1 · Multi-Factor & Time-Series Screener
            </span>
          </div>
          <h2 className="text-2xl font-bold text-white mt-0.5">
            Top 10 High-Conviction Bets — Industries & Market Caps
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Scanned <span className="text-slate-200 font-semibold">{data.total_universe_scanned}</span> liquid NSE stocks ·{' '}
            {data.macro.macro_summary}
          </p>
        </div>

        <form onSubmit={handleQuickAnalyze} className="flex items-center gap-2 w-full lg:w-96">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Analyze any NSE ticker (e.g. HAL, TRENT, CDSL)..."
              className="w-full bg-[#0d1424] border border-slate-700/80 rounded-xl pl-9 pr-3 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-bold transition-colors cursor-pointer shrink-0"
          >
            Deep Dive
          </button>
        </form>
      </div>

      {/* Live Sector Rotation Strip */}
      <div className="bg-[#0d1424] border border-slate-800/90 rounded-2xl p-4">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-sky-400" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Live Sector Rotation & Micro-Trend Breadth (vs NIFTY 50)
            </h3>
          </div>
          <span className="text-[11px] text-slate-400">Click any industry to view its Top 10 bets</span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 xl:grid-cols-9 gap-2">
          {data.macro.sector_trends.map((st) => {
            const active = mode === 'industry' && selectedIndustry === st.industry;
            const regimeColor =
              st.regime === 'Leading'
                ? 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30'
                : st.regime === 'Improving'
                ? 'text-sky-300 bg-sky-500/15 border-sky-500/30'
                : st.regime === 'Weakening'
                ? 'text-amber-300 bg-amber-500/15 border-amber-500/30'
                : 'text-rose-300 bg-rose-500/15 border-rose-500/30';
            return (
              <button
                key={st.industry}
                onClick={() => {
                  setMode('industry');
                  setSelectedIndustry(st.industry);
                }}
                className={`text-left p-2.5 rounded-xl border transition-all cursor-pointer ${
                  active
                    ? 'bg-sky-500/15 border-sky-400 shadow-sm shadow-sky-500/20'
                    : 'bg-slate-900/70 border-slate-800 hover:border-slate-600'
                }`}
              >
                <div className="text-[11px] font-semibold text-slate-200 truncate" title={st.industry}>
                  {st.industry.replace('Banking & Financial Services', 'Banking & Fin').replace('Information Technology', 'IT Services').replace('Capital Goods & Infra', 'Cap Goods')}
                </div>
                <div className="flex items-center justify-between mt-1.5">
                  <span className={`font-mono-num text-xs font-bold ${st.return_3m_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {st.return_3m_pct >= 0 ? '+' : ''}
                    {st.return_3m_pct.toFixed(1)}%
                  </span>
                  <span className={`text-[10px] px-1.5 py-0.5 rounded border font-medium ${regimeColor}`}>
                    {st.regime}
                  </span>
                </div>
                <div className="text-[10px] text-slate-400 mt-1 font-mono-num">
                  RS {st.relative_strength_vs_nifty >= 0 ? '+' : ''}
                  {st.relative_strength_vs_nifty.toFixed(1)}% · {Math.round(st.breadth_pct)}% &gt;50D
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Mode & Filter Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex bg-slate-900 border border-slate-800 rounded-xl p-1">
            <button
              onClick={() => setMode('overall')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
                mode === 'overall' ? 'bg-emerald-500 text-slate-950' : 'text-slate-300 hover:text-white'
              }`}
            >
              Top 10 Across Industries
            </button>
            <button
              onClick={() => setMode('cap')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
                mode === 'cap' ? 'bg-emerald-500 text-slate-950' : 'text-slate-300 hover:text-white'
              }`}
            >
              Top 10 by Market Cap
            </button>
            <button
              onClick={() => setMode('industry')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
                mode === 'industry' ? 'bg-emerald-500 text-slate-950' : 'text-slate-300 hover:text-white'
              }`}
            >
              Top 10 by Industry
            </button>
          </div>

          {mode === 'cap' && (
            <div className="inline-flex items-center gap-1.5">
              {(['Large Cap', 'Mid Cap', 'Small Cap'] as const).map((cap) => (
                <button
                  key={cap}
                  onClick={() => setSelectedCap(cap)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer transition-colors ${
                    selectedCap === cap
                      ? 'bg-sky-500/20 text-sky-300 border-sky-400/50'
                      : 'bg-slate-900/70 text-slate-400 border-slate-800 hover:text-slate-200'
                  }`}
                >
                  {cap} ({data.top_10_by_cap[cap]?.length || 0})
                </button>
              ))}
            </div>
          )}

          {mode === 'industry' && (
            <select
              value={selectedIndustry}
              onChange={(e) => setSelectedIndustry(e.target.value)}
              className="bg-slate-900 border border-slate-700 text-slate-100 text-xs font-medium rounded-lg px-3 py-1.5 focus:outline-none focus:border-sky-400"
            >
              {data.industries.map((ind) => (
                <option key={ind} value={ind}>
                  {ind} ({data.top_10_by_industry[ind]?.length || 0})
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <Filter className="w-3.5 h-3.5" />
          <span>Sort:</span>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
            className="bg-slate-900 border border-slate-800 text-slate-200 text-xs rounded-lg px-2.5 py-1.5 focus:outline-none"
          >
            <option value="composite_score">Composite Score</option>
            <option value="expected_upside_pct">Expected Upside %</option>
            <option value="confidence_score">Confidence Level</option>
            <option value="risk_reward_ratio">Risk / Reward Ratio</option>
          </select>
        </div>
      </div>

      {/* Main Screener Table */}
      <div className="bg-[#0d1424] border border-slate-800/90 rounded-2xl overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-800 bg-[#090f1d] text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <th className="py-3.5 px-4 w-10">#</th>
                <th className="py-3.5 px-4">Stock / Sector / Cap</th>
                <th className="py-3.5 px-4 text-right">Live LTP</th>
                <th className="py-3.5 px-4">Composite & Pillars</th>
                <th className="py-3.5 px-4">Financials</th>
                <th className="py-3.5 px-4">Target Range ({data.horizon_months}M)</th>
                <th className="py-3.5 px-4">Stop Loss & R:R</th>
                <th className="py-3.5 px-4">Confidence</th>
                <th className="py-3.5 px-4">News Pulse</th>
                <th className="py-3.5 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 text-xs">
              {activeRows.map((stock, idx) => {
                const posDay = stock.day_change_pct >= 0;
                const posUp = stock.expected_upside_pct >= 0;
                return (
                  <tr
                    key={stock.symbol}
                    onClick={() => onSelectStock(stock.symbol)}
                    className="hover:bg-slate-800/40 transition-colors cursor-pointer group"
                  >
                    <td className="py-4 px-4 font-mono-num text-slate-500 font-semibold">{idx + 1}</td>
                    <td className="py-4 px-4">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-white text-sm group-hover:text-emerald-300 transition-colors">
                          {stock.symbol}
                        </span>
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                          {stock.cap_category}
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-400 truncate max-w-[210px] mt-0.5">{stock.name}</div>
                      <div className="text-[10px] text-sky-400/90 mt-0.5">{stock.industry}</div>
                    </td>

                    <td className="py-4 px-4 text-right font-mono-num">
                      <div className="font-bold text-slate-100 text-sm">{formatINR(stock.ltp, 2)}</div>
                      <div
                        className={`inline-flex items-center gap-0.5 text-[11px] mt-0.5 ${
                          posDay ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {posDay ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                        {posDay ? '+' : ''}
                        {stock.day_change_pct.toFixed(2)}%
                      </div>
                    </td>

                    <td className="py-4 px-4 min-w-[165px]">
                      <div className="flex items-center gap-2">
                        <span className="font-mono-num text-sm font-bold text-white">
                          {stock.composite_score.toFixed(1)}
                        </span>
                        <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              stock.composite_score >= 70
                                ? 'bg-emerald-400'
                                : stock.composite_score >= 58
                                ? 'bg-sky-400'
                                : 'bg-amber-400'
                            }`}
                            style={{ width: `${stock.composite_score}%` }}
                          />
                        </div>
                      </div>
                      <div className="grid grid-cols-4 gap-1 mt-1.5 text-[10px] text-slate-400 font-mono-num">
                        <span title="Fundamentals">F:{Math.round(stock.fundamental_score)}</span>
                        <span title="Technicals">T:{Math.round(stock.technical_score)}</span>
                        <span title="ETS+ARIMA Forecast">TS:{Math.round(stock.forecast_score)}</span>
                        <span title="Macro & Sector">M:{Math.round(stock.macro_micro_score)}</span>
                      </div>
                    </td>

                    <td className="py-4 px-4 font-mono-num text-[11px] text-slate-300 space-y-0.5">
                      <div>
                        <span className="text-slate-500">PE:</span> {stock.pe_ratio ? `${stock.pe_ratio}x` : '—'}{' '}
                        <span className="text-slate-500 ml-1.5">ROE:</span>{' '}
                        {stock.roe_pct !== null ? `${stock.roe_pct}%` : '—'}
                      </div>
                      <div>
                        <span className="text-slate-500">RevG:</span>{' '}
                        <span className={(stock.revenue_growth_pct ?? 0) >= 10 ? 'text-emerald-400' : 'text-slate-300'}>
                          {stock.revenue_growth_pct !== null ? `${stock.revenue_growth_pct > 0 ? '+' : ''}${stock.revenue_growth_pct}%` : '—'}
                        </span>
                      </div>
                      <div className="text-[10px] text-slate-500">{formatCr(stock.market_cap_cr)}</div>
                    </td>

                    <td className="py-4 px-4 font-mono-num">
                      <div className="font-semibold text-emerald-300">
                        {formatINR(stock.target_low)} – {formatINR(stock.target_high)}
                      </div>
                      <div className={`text-[11px] mt-0.5 ${posUp ? 'text-emerald-400' : 'text-rose-400'}`}>
                        Base: {posUp ? '+' : ''}
                        {stock.expected_upside_pct.toFixed(1)}%
                      </div>
                    </td>

                    <td className="py-4 px-4 font-mono-num">
                      <div className="text-rose-300 font-medium">
                        {formatINR(stock.stop_loss_low)} – {formatINR(stock.stop_loss_high)}
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        R:R <span className="text-slate-200 font-semibold">{stock.risk_reward_ratio.toFixed(2)}x</span>
                      </div>
                    </td>

                    <td className="py-4 px-4">
                      <ConfidenceBadge score={stock.confidence_score} tier={stock.confidence_tier} />
                    </td>

                    <td className="py-4 px-4 max-w-[200px]">
                      <div className="flex items-center gap-1.5">
                        <Newspaper className="w-3 h-3 text-slate-400 shrink-0" />
                        <span
                          className={`text-[11px] font-semibold ${
                            stock.news_sentiment_label === 'Positive'
                              ? 'text-emerald-400'
                              : stock.news_sentiment_label === 'Negative'
                              ? 'text-rose-400'
                              : 'text-slate-300'
                          }`}
                        >
                          {stock.news_sentiment_label}
                        </span>
                      </div>
                      <p className="text-[10px] text-slate-400 truncate mt-0.5" title={stock.headline_preview}>
                        {stock.headline_preview}
                      </p>
                    </td>

                    <td className="py-4 px-4 text-right">
                      <div className="flex flex-col items-end gap-1.5">
                        <ActionBadge action={stock.action} />
                        <span className="inline-flex items-center gap-1 text-[11px] text-sky-400 group-hover:translate-x-0.5 transition-transform">
                          <span>Why?</span>
                          <ArrowRight className="w-3 h-3" />
                        </span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Quick Cap Leaders Cards Summary */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {(['Large Cap', 'Mid Cap', 'Small Cap'] as const).map((cap) => {
          const top3 = (data.top_10_by_cap[cap] || []).slice(0, 3);
          return (
            <div key={cap} className="bg-[#0d1424] border border-slate-800 rounded-2xl p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Flame className="w-4 h-4 text-amber-400" />
                  <h4 className="text-sm font-bold text-white">{cap} Leaders</h4>
                </div>
                <button
                  onClick={() => {
                    setMode('cap');
                    setSelectedCap(cap);
                  }}
                  className="text-[11px] text-sky-400 hover:text-sky-300 cursor-pointer inline-flex items-center gap-0.5"
                >
                  View Top 10 <ArrowUpRight className="w-3 h-3" />
                </button>
              </div>
              <div className="space-y-2">
                {top3.map((s) => (
                  <div
                    key={s.symbol}
                    onClick={() => onSelectStock(s.symbol)}
                    className="flex items-center justify-between p-2.5 rounded-xl bg-slate-900/70 hover:bg-slate-800/80 border border-slate-800/80 cursor-pointer transition-colors"
                  >
                    <div>
                      <div className="text-xs font-bold text-white">{s.symbol}</div>
                      <div className="text-[10px] text-slate-400">{s.industry}</div>
                    </div>
                    <div className="text-right font-mono-num">
                      <div className="text-xs font-semibold text-emerald-400">
                        {s.expected_upside_pct >= 0 ? '+' : ''}
                        {s.expected_upside_pct.toFixed(1)}% upside
                      </div>
                      <div className="text-[10px] text-slate-400">Score {s.composite_score.toFixed(1)}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
