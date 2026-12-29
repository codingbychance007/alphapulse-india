import type { ConfidenceTier, DataFreshness, RecommendationAction, VerificationAudit } from '../types';
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, ShieldCheck } from 'lucide-react';

export function formatINR(value: number | null | undefined, decimals = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function formatCr(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  if (value >= 100000) return `₹${(value / 100000).toFixed(2)}L Cr`;
  return `₹${Math.round(value).toLocaleString('en-IN')} Cr`;
}

export function ActionBadge({ action }: { action: RecommendationAction | string }) {
  const styles: Record<string, string> = {
    'STRONG BUY': 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
    BUY: 'bg-teal-500/20 text-teal-300 border-teal-500/40',
    ACCUMULATE: 'bg-sky-500/20 text-sky-300 border-sky-500/40',
    HOLD: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
    TRIM: 'bg-orange-500/20 text-orange-300 border-orange-500/40',
    SELL: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold tracking-wide border ${
        styles[action] || 'bg-slate-800 text-slate-300 border-slate-700'
      }`}
    >
      {action}
    </span>
  );
}

export function ConfidenceBadge({ score, tier }: { score: number; tier: ConfidenceTier }) {
  const colors: Record<ConfidenceTier, string> = {
    High: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30',
    Medium: 'text-amber-300 bg-amber-500/10 border-amber-500/30',
    Low: 'text-rose-300 bg-rose-500/10 border-rose-500/30',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-xs font-medium border font-mono-num ${colors[tier]}`}
    >
      <span>{tier}</span>
      <span className="opacity-80">{Math.round(score)}%</span>
    </span>
  );
}

export function FreshnessBadge({ freshness }: { freshness?: DataFreshness }) {
  if (!freshness) return null;
  const ageMin = Math.floor(freshness.age_seconds / 60);
  const ageLabel = ageMin < 1 ? 'Just now' : ageMin < 60 ? `${ageMin}m ago` : `${Math.floor(ageMin / 60)}h ago`;
  const style =
    freshness.status === 'LIVE'
      ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
      : freshness.status === 'FRESH'
      ? 'bg-sky-500/15 text-sky-300 border-sky-500/30'
      : 'bg-amber-500/15 text-amber-300 border-amber-500/30';

  return (
    <span
      title={`${freshness.source} · Updated ${new Date(freshness.as_of_utc).toLocaleString()}`}
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${style}`}
    >
      <span
        className={`w-1.5 h-1.5 rounded-full ${
          freshness.status === 'LIVE'
            ? 'bg-emerald-400 animate-pulse'
            : freshness.status === 'FRESH'
            ? 'bg-sky-400'
            : 'bg-amber-400'
        }`}
      />
      <span>{freshness.status}</span>
      <span className="opacity-75">· {ageLabel}</span>
    </span>
  );
}

export function VerificationBadge({ audit }: { audit: VerificationAudit }) {
  if (audit.overall_status === 'VERIFIED') {
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/35">
        <ShieldCheck className="w-3.5 h-3.5" />
        Verified Consensus ({Math.round(audit.consensus_agreement_pct)}%)
      </span>
    );
  }
  if (audit.overall_status === 'VERIFIED_WITH_CAUTIONS') {
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/35">
        <AlertTriangle className="w-3.5 h-3.5" />
        Verified with Cautions ({Math.round(audit.consensus_agreement_pct)}%)
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/35">
      <ShieldAlert className="w-3.5 h-3.5" />
      Agents Flagged Conflict ({Math.round(audit.consensus_agreement_pct)}%)
    </span>
  );
}

export function ScoreBar({ value, label }: { value: number; label?: string }) {
  const color = value >= 72 ? 'bg-emerald-400' : value >= 55 ? 'bg-sky-400' : value >= 42 ? 'bg-amber-400' : 'bg-rose-400';
  return (
    <div className="w-full">
      {label && (
        <div className="flex justify-between text-xs mb-1">
          <span className="text-slate-400">{label}</span>
          <span className="font-mono-num text-slate-200 font-medium">{value.toFixed(0)}/100</span>
        </div>
      )}
      <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.min(100, Math.max(4, value))}%` }} />
      </div>
    </div>
  );
}

export function StatusIcon({ status }: { status: string }) {
  if (status === 'VERIFIED') return <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />;
  if (status === 'CAUTION') return <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />;
  if (status === 'CONFLICT') return <ShieldAlert className="w-4 h-4 text-rose-400 shrink-0" />;
  return <Clock className="w-4 h-4 text-sky-400 shrink-0" />;
}
