import { useState } from 'react';
import { Bot, CheckCircle2, ExternalLink, KeyRound, Upload, X } from 'lucide-react';
import { api } from '../api/client';
import type { AgentEnvironmentStatus, KiteStatusResponse } from '../types';

interface KiteConnectModalProps {
  open: boolean;
  onClose: () => void;
  kiteStatus?: KiteStatusResponse;
  agentStatus?: AgentEnvironmentStatus;
  onMetaUpdated: () => void;
  onConnectionChanged: () => void;
}

export function KiteConnectModal({
  open,
  onClose,
  kiteStatus,
  agentStatus,
  onMetaUpdated,
  onConnectionChanged,
}: KiteConnectModalProps) {
  const [apiKey, setApiKey] = useState('');
  const [apiSecret, setApiSecret] = useState('');
  const [requestToken, setRequestToken] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleSaveKeys = async () => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.configureKite(apiKey, apiSecret);
      setMessage(res.mode_note);
      onMetaUpdated();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to save Kite credentials');
    } finally {
      setBusy(false);
    }
  };

  const handleExchangeToken = async () => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.exchangeKiteToken(requestToken);
      setMessage(`Connected as ${res.user_name || res.user_id}!`);
      setRequestToken('');
      onConnectionChanged();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Token exchange failed');
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnect = async () => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await api.disconnectKite();
      setMessage('Disconnected Zerodha Kite session.');
      onConnectionChanged();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to disconnect Kite session');
    } finally {
      setBusy(false);
    }
  };

  const handleClearCsv = async () => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await api.clearPortfolioCsv();
      setMessage('Cleared uploaded CSV. Reverted to Kite / Demo portfolio mode.');
      onConnectionChanged();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to clear uploaded CSV');
    } finally {
      setBusy(false);
    }
  };

  const handleCsvUpload = async (file: File) => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.uploadPortfolioCsv(file);
      setMessage(`Loaded ${res.equities_loaded} equities & ${res.mutual_funds_loaded} Coin funds from CSV!`);
      onConnectionChanged();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'CSV import failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-[#0d1424] border border-slate-800 rounded-2xl max-w-xl w-full shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <KeyRound className="w-5 h-5 text-sky-400" />
            <h2 className="text-base font-bold text-white">Zerodha Kite Connect & AI Agent Bridges</h2>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white cursor-pointer">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-5 max-h-[80vh] overflow-y-auto">
          {/* Status Banner */}
          <div className="p-3.5 rounded-xl bg-slate-900/90 border border-slate-800 text-xs text-slate-300 space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-white">Kite Status</span>
              <span className={kiteStatus?.connected ? 'text-emerald-400 font-semibold' : 'text-amber-300 font-semibold'}>
                {kiteStatus?.connected ? `Connected (${kiteStatus.user_id})` : kiteStatus?.configured ? 'Configured (Login Needed)' : 'Fallback Mode'}
              </span>
            </div>
            <p className="text-slate-400">{kiteStatus?.mode_note}</p>
          </div>

          {message && (
            <div className="p-3 rounded-lg bg-emerald-500/15 border border-emerald-500/35 text-emerald-300 text-xs flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{message}</span>
            </div>
          )}
          {error && (
            <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/35 text-rose-300 text-xs">
              {error}
            </div>
          )}

          {/* Step 1: API Key & Secret */}
          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              1. Kite Connect API Credentials (stored locally)
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <input
                type="text"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={kiteStatus?.api_key_masked ? `Saved: ${kiteStatus.api_key_masked}` : 'Kite API Key'}
                className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-sky-500"
              />
              <input
                type="password"
                value={apiSecret}
                onChange={(e) => setApiSecret(e.target.value)}
                placeholder="Kite API Secret"
                className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-sky-500"
              />
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={handleSaveKeys}
                disabled={busy || !apiKey.trim()}
                className="px-3.5 py-1.5 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
              >
                Save Credentials
              </button>
              {kiteStatus?.login_url && (
                <a
                  href={kiteStatus.login_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-300 text-xs font-semibold"
                >
                  <span>Open Zerodha OAuth Login</span>
                  <ExternalLink className="w-3.5 h-3.5" />
                </a>
              )}
              {kiteStatus?.connected && (
                <button
                  onClick={handleDisconnect}
                  disabled={busy}
                  className="px-3 py-1.5 rounded-lg bg-rose-500/15 text-rose-300 border border-rose-500/30 text-xs font-semibold cursor-pointer"
                >
                  Disconnect
                </button>
              )}
            </div>
          </div>

          {/* Step 2: Manual request_token paste if redirect URL isn't set to localhost */}
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              2. Complete Session (if redirect isn't pointed to localhost:8000/api/kite/callback)
            </h3>
            <div className="flex gap-2">
              <input
                type="text"
                value={requestToken}
                onChange={(e) => setRequestToken(e.target.value)}
                placeholder="Paste request_token from Zerodha redirect URL..."
                className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-500"
              />
              <button
                onClick={handleExchangeToken}
                disabled={busy || !requestToken.trim()}
                className="px-3.5 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
              >
                Activate Session
              </button>
            </div>
          </div>

          {/* Alternative: Zerodha CSV Upload */}
          <div className="pt-3 border-t border-slate-800 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Or Import Zerodha Console / Kite Holdings CSV
            </h3>
            <label className="flex items-center justify-center gap-2 px-4 py-3 rounded-xl border border-dashed border-slate-700 hover:border-sky-500/60 bg-slate-950/60 text-xs text-slate-300 cursor-pointer transition-colors">
              <Upload className="w-4 h-4 text-sky-400" />
              <span>Choose Zerodha holdings CSV (Equities & Coin MFs)</span>
              <input
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = '';
                  if (file) handleCsvUpload(file);
                }}
              />
            </label>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={handleClearCsv}
                disabled={busy}
                className="text-[11px] text-slate-400 hover:text-rose-300 underline cursor-pointer disabled:opacity-40"
              >
                Clear uploaded CSV (revert to Kite / Demo)
              </button>
            </div>
          </div>

          {/* Claude Pro & ChatGPT Plus CLI Bridge Status */}
          {agentStatus && (
            <div className="pt-3 border-t border-slate-800 space-y-2">
              <div className="flex items-center gap-2">
                <Bot className="w-4 h-4 text-violet-400" />
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                  Claude Pro & ChatGPT Plus Agent Bridges
                </h3>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between">
                  <span className="text-slate-300">Claude Code CLI</span>
                  <span className={agentStatus.claude_cli_available ? 'text-emerald-400 font-semibold' : 'text-amber-300'}>
                    {agentStatus.claude_cli_available ? 'Detected' : 'Fallback Active'}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between">
                  <span className="text-slate-300">Codex CLI (Plus)</span>
                  <span className={agentStatus.codex_cli_available ? 'text-emerald-400 font-semibold' : 'text-amber-300'}>
                    {agentStatus.codex_cli_available ? 'Detected' : 'Fallback Active'}
                  </span>
                </div>
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed">{agentStatus.setup_hint}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
