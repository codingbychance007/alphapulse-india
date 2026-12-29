import type {
  AgentEnvironmentStatus,
  KiteStatusResponse,
  PortfolioAnalysisResponse,
  ScreenerResponse,
  StockDeepDiveResponse,
} from '../types';

const API_BASE = '/api';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getScreener(horizonMonths = 9, forceRefresh = false): Promise<ScreenerResponse> {
    return request(`/screener?horizon_months=${horizonMonths}&force_refresh=${forceRefresh}`);
  },

  getStockDeepDive(symbol: string, horizonMonths = 9, forceRefresh = false, useCli = true): Promise<StockDeepDiveResponse> {
    return request(
      `/stock/${encodeURIComponent(symbol.trim().toUpperCase())}?horizon_months=${horizonMonths}&force_refresh=${forceRefresh}&use_cli=${useCli}`
    );
  },

  getPortfolio(horizonMonths = 9, forceRefresh = false): Promise<PortfolioAnalysisResponse> {
    return request(`/portfolio?horizon_months=${horizonMonths}&force_refresh=${forceRefresh}`);
  },

  getKiteStatus(): Promise<KiteStatusResponse> {
    return request('/kite/status');
  },

  configureKite(apiKey: string, apiSecret: string, accessToken = ''): Promise<KiteStatusResponse> {
    return request('/kite/configure', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: apiKey, api_secret: apiSecret, access_token: accessToken }),
    });
  },

  exchangeKiteToken(requestToken: string): Promise<KiteStatusResponse> {
    return request('/kite/exchange-token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ request_token: requestToken }),
    });
  },

  disconnectKite(): Promise<KiteStatusResponse> {
    return request('/kite/disconnect', { method: 'POST' });
  },

  getAgentStatus(): Promise<AgentEnvironmentStatus> {
    return request('/agents/status');
  },

  async uploadPortfolioCsv(file: File): Promise<{ equities_loaded: number; mutual_funds_loaded: number }> {
    const form = new FormData();
    form.append('file', file);
    return request('/portfolio/upload-csv', { method: 'POST', body: form });
  },

  clearPortfolioCsv(): Promise<{ status: string }> {
    return request('/portfolio/clear-csv', { method: 'POST' });
  },
};
