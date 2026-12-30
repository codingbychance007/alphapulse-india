import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from './api/client';
import { DeepDiveScreen } from './components/DeepDiveScreen';
import { KiteConnectModal } from './components/KiteConnectModal';
import { PortfolioScreen } from './components/PortfolioScreen';
import { ScreenerScreen } from './components/ScreenerScreen';
import { TopBar, type ActiveTab } from './components/TopBar';
import type {
  AgentEnvironmentStatus,
  KiteStatusResponse,
  PortfolioAnalysisResponse,
  ScreenerResponse,
  StockDeepDiveResponse,
} from './types';

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>('screener');
  const [horizonMonths, setHorizonMonths] = useState<number>(9);
  const [selectedSymbol, setSelectedSymbol] = useState<string>('HDFCBANK');

  const [screenerData, setScreenerData] = useState<ScreenerResponse | null>(null);
  const [screenerLoading, setScreenerLoading] = useState<boolean>(true);
  const [screenerError, setScreenerError] = useState<string | null>(null);

  const [deepDiveData, setDeepDiveData] = useState<StockDeepDiveResponse | null>(null);
  const [deepDiveLoading, setDeepDiveLoading] = useState<boolean>(false);
  const [deepDiveError, setDeepDiveError] = useState<string | null>(null);

  const [portfolioData, setPortfolioData] = useState<PortfolioAnalysisResponse | null>(null);
  const [portfolioLoading, setPortfolioLoading] = useState<boolean>(false);
  const [portfolioError, setPortfolioError] = useState<string | null>(null);

  const [kiteStatus, setKiteStatus] = useState<KiteStatusResponse | undefined>();
  const [agentStatus, setAgentStatus] = useState<AgentEnvironmentStatus | undefined>();
  const [kiteModalOpen, setKiteModalOpen] = useState<boolean>(false);
  const [refreshing, setRefreshing] = useState<boolean>(false);

  const userPickedSymbolRef = useRef<boolean>(false);
  const deepDiveReqIdRef = useRef<number>(0);

  const loadMeta = useCallback(async () => {
    try {
      const [ks, as] = await Promise.all([api.getKiteStatus(), api.getAgentStatus()]);
      setKiteStatus(ks);
      setAgentStatus(as);
    } catch {
      // backend warming up
    }
  }, []);

  const loadScreener = useCallback(
    async (forceRefresh = false) => {
      setScreenerLoading(true);
      setScreenerError(null);
      try {
        const res = await api.getScreener(horizonMonths, forceRefresh);
        setScreenerData(res);
        if (res.top_10_overall.length > 0 && !userPickedSymbolRef.current) {
          setSelectedSymbol(res.top_10_overall[0].symbol);
        }
      } catch (e: unknown) {
        setScreenerError(e instanceof Error ? e.message : 'Screener request failed');
      } finally {
        setScreenerLoading(false);
      }
    },
    [horizonMonths]
  );

  const loadDeepDive = useCallback(
    async (sym: string, forceRefresh = false) => {
      const reqId = ++deepDiveReqIdRef.current;
      setDeepDiveLoading(true);
      setDeepDiveError(null);
      try {
        const res = await api.getStockDeepDive(sym, horizonMonths, forceRefresh, true);
        if (reqId === deepDiveReqIdRef.current) {
          setDeepDiveData(res);
        }
      } catch (e: unknown) {
        if (reqId === deepDiveReqIdRef.current) {
          setDeepDiveError(e instanceof Error ? e.message : 'Deep dive failed');
        }
      } finally {
        if (reqId === deepDiveReqIdRef.current) {
          setDeepDiveLoading(false);
        }
      }
    },
    [horizonMonths]
  );

  const loadPortfolio = useCallback(
    async (forceRefresh = false) => {
      setPortfolioLoading(true);
      setPortfolioError(null);
      try {
        const res = await api.getPortfolio(horizonMonths, forceRefresh);
        setPortfolioData(res);
        loadMeta();
      } catch (e: unknown) {
        setPortfolioError(e instanceof Error ? e.message : 'Portfolio analysis failed');
      } finally {
        setPortfolioLoading(false);
      }
    },
    [horizonMonths]
  );

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    loadScreener(false);
  }, [loadScreener]);

  useEffect(() => {
    if (activeTab === 'deepdive') {
      loadDeepDive(selectedSymbol, false);
    } else if (activeTab === 'portfolio' && !portfolioData) {
      loadPortfolio(false);
    }
  }, [activeTab, selectedSymbol, loadDeepDive, loadPortfolio, portfolioData]);

  const handleSelectStock = (sym: string) => {
    userPickedSymbolRef.current = true;
    setSelectedSymbol(sym);
    setActiveTab('deepdive');
  };

  const handleForceRefresh = async () => {
    setRefreshing(true);
    try {
      if (activeTab === 'screener') {
        await loadScreener(true);
      } else if (activeTab === 'deepdive') {
        await loadDeepDive(selectedSymbol, true);
      } else {
        await loadPortfolio(true);
      }
    } finally {
      setRefreshing(false);
    }
  };

  const activeFreshness =
    activeTab === 'screener'
      ? screenerData?.freshness
      : activeTab === 'deepdive'
      ? deepDiveData?.freshness
      : portfolioData?.freshness;

  const quickSymbols = screenerData?.top_10_overall.map((s) => s.symbol) || ['HDFCBANK', 'ICICIBANK', 'TCS', 'HAL', 'SUNPHARMA'];

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex flex-col">
      <TopBar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        macro={screenerData?.macro || deepDiveData?.macro_context}
        freshness={activeFreshness}
        kiteStatus={kiteStatus}
        agentStatus={agentStatus}
        horizonMonths={horizonMonths}
        onHorizonChange={(m) => {
          setHorizonMonths(m);
          setPortfolioData(null);
          setDeepDiveData(null);
        }}
        refreshing={refreshing}
        onForceRefresh={handleForceRefresh}
        onOpenKiteModal={() => setKiteModalOpen(true)}
        selectedSymbol={selectedSymbol}
      />

      <main className="flex-1 pb-12">
        {activeTab === 'screener' && (
          <ScreenerScreen
            data={screenerData}
            loading={screenerLoading}
            error={screenerError}
            onSelectStock={handleSelectStock}
            onRetry={() => loadScreener(true)}
          />
        )}

        {activeTab === 'deepdive' && (
          <DeepDiveScreen
            data={deepDiveData}
            loading={deepDiveLoading}
            error={deepDiveError}
            symbol={selectedSymbol}
            quickSymbols={quickSymbols}
            onSelectSymbol={(sym) => {
              userPickedSymbolRef.current = true;
              setSelectedSymbol(sym);
            }}
            onBackToScreener={() => setActiveTab('screener')}
          />
        )}

        {activeTab === 'portfolio' && (
          <PortfolioScreen
            data={portfolioData}
            kiteStatus={kiteStatus}
            loading={portfolioLoading}
            error={portfolioError}
            onSelectStock={handleSelectStock}
            onOpenKiteModal={() => setKiteModalOpen(true)}
            onRetry={() => loadPortfolio(true)}
          />
        )}
      </main>

      <footer className="border-t border-slate-800/70 bg-[#070b14] py-4 px-6 text-center text-[11px] text-slate-500">
        AlphaPulse India Local Prototype · Multi-Agent Quant + Time-Series + Live News Analyzer · For research &amp;
        educational decision-support only (not SEBI-registered investment advice).
      </footer>

      <KiteConnectModal
        open={kiteModalOpen}
        onClose={() => setKiteModalOpen(false)}
        kiteStatus={kiteStatus}
        agentStatus={agentStatus}
        onMetaUpdated={() => {
          loadMeta();
        }}
        onConnectionChanged={() => {
          loadMeta();
          loadScreener(true);
          loadPortfolio(true);
          if (activeTab === 'deepdive') {
            loadDeepDive(selectedSymbol, true);
          }
        }}
      />
    </div>
  );
}
