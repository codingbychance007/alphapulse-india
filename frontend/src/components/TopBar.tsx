import {
  Activity,
  Bot,
  Briefcase,
  LineChart,
  Link2,
  RefreshCw,
  Search,
  SlidersHorizontal,
} from 'lucide-react';
import type { AgentEnvironmentStatus, DataFreshness, KiteStatusResponse, MacroSnapshot } from '../types';
import { FreshnessBadge } from './Badges';

export type ActiveTab = 'screener' | 'deepdive' | 'portfolio';

interface TopBarProps {
  activeTab: ActiveTab;
  onSelectTab: (tab: ActiveTab) => void;
  macro?: MacroSnapshot;
  freshness?: DataFreshness;
  kiteStatus?: KiteStatusResponse;
  agentStatus?: AgentEnvironmentStatus;
  horizonMonths: number;
  onHorizonChange: (m: number) => void;
  refreshing: boolean;
  onForceRefresh: () => void;
  onOpenKiteModal: () => void;
  selectedSymbol: string;
}

export function TopBar({
  activeTab,
  onSelectTab,
  macro,
  freshness,
  kiteStatus,
  agentStatus,
  horizonMonths,
  onHorizonChange,
  refreshing,
  onForceRefresh,
  onOpenKiteModal,
  selectedSymbol,
}: TopBarProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#070b14]/95 backdrop-blur-md">
      {/* Live Macro Ticker Strip */}
      {macro && macro.indicators.length > 0 && (
        <div className="border-b border-slate-800/60 bg-[#0a101d] px-4 py-1.5 overflow-x-auto">
          <div className="max-w-[1440px] mx-auto flex items-center justify-between gap-6 text-xs whitespace-nowrap">
            <div className="flex items-center gap-5">
              <span className="inline-flex items-center gap-1.5 text-slate-400 font-medium">
                <Activity className="w-3.5 h-3.5 text-emerald-400" />
                <span>{macro.market_regime}</span>
              </span>
              {macro.indicators.map((ind) => {
                const pos = (ind.change_pct ?? 0) >= 0;
                return (
                  <div key={ind.symbol} className="flex items-center gap-1.5" title={ind.impact_note}>
                    <span className="text-slate-400">{ind.name}</span>
                    <span className="font-mono-num font-semibold text-slate-100">
                      {ind.value !== null ? ind.value.toLocaleString('en-IN') : '—'}
                    </span>
                    {ind.change_pct !== null && (
                      <span className={`font-mono-num ${pos ? 'text-emerald-400' : 'text-rose-400'}`}>
                        {pos ? '+' : ''}
                        {ind.change_pct.toFixed(2)}%
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
            <div className="hidden xl:flex items-center gap-2 text-slate-400">
              <Bot className="w-3.5 h-3.5 text-sky-400" />
              <span className="truncate max-w-xs">{agentStatus?.active_mode || 'Multi-Agent Verifier Active'}</span>
            </div>
          </div>
        </div>
      )}

      {/* Main Navigation Row */}
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-emerald-500 to-sky-500 flex items-center justify-center shadow-lg shadow-emerald-500/20">
              <LineChart className="w-5 h-5 text-slate-950 stroke-[2.5]" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white leading-tight">AlphaPulse India</h1>
              <p className="text-[11px] text-slate-400">NSE Multi-Agent Screener & Kite/Coin Advisor</p>
            </div>
          </div>

          <nav className="flex items-center bg-slate-900/90 border border-slate-800 rounded-xl p-1">
            <button
              onClick={() => onSelectTab('screener')}
              className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                activeTab === 'screener'
                  ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/35 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 border border-transparent'
              }`}
            >
              <SlidersHorizontal className="w-3.5 h-3.5" />
              <span>1. Stock Screener</span>
            </button>
            <button
              onClick={() => onSelectTab('deepdive')}
              className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                activeTab === 'deepdive'
                  ? 'bg-sky-500/20 text-sky-300 border border-sky-500/35 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 border border-transparent'
              }`}
            >
              <Search className="w-3.5 h-3.5" />
              <span>2. Deep Dive ({selectedSymbol})</span>
            </button>
            <button
              onClick={() => onSelectTab('portfolio')}
              className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                activeTab === 'portfolio'
                  ? 'bg-violet-500/20 text-violet-300 border border-violet-500/35 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 border border-transparent'
              }`}
            >
              <Briefcase className="w-3.5 h-3.5" />
              <span>3. Kite & Coin Portfolio</span>
            </button>
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          <FreshnessBadge freshness={freshness} />

          <select
            value={horizonMonths}
            onChange={(e) => onHorizonChange(Number(e.target.value))}
            title="Forecast & Target Horizon"
            className="hidden md:block bg-slate-900 border border-slate-700/80 text-slate-200 text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-emerald-500"
          >
            <option value={6}>6M Positional</option>
            <option value={9}>6–12M Positional</option>
            <option value={12}>12M Target</option>
          </select>

          <button
            onClick={onForceRefresh}
            disabled={refreshing}
            title="Force fetch live market prices, fundamentals & news"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700/80 text-xs font-medium text-slate-200 transition-colors cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin text-emerald-400' : ''}`} />
            <span className="hidden sm:inline">{refreshing ? 'Syncing...' : 'Live Sync'}</span>
          </button>

          <button
            onClick={onOpenKiteModal}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
              kiteStatus?.connected
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40 hover:bg-emerald-500/25'
                : 'bg-sky-500/15 text-sky-300 border-sky-500/40 hover:bg-sky-500/25'
            }`}
          >
            <Link2 className="w-3.5 h-3.5" />
            <span>{kiteStatus?.connected ? `Kite: ${kiteStatus.user_id || 'Live'}` : 'Connect Kite'}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
