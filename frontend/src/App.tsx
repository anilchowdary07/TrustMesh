import { useCallback, useEffect, useState } from "react";
import { Calculator, Layers, Network, PlugZap, ShieldCheck } from "lucide-react";
import {
  api,
  type ClaimQueueItem,
  type LiveKpisResponse,
  type MemoryInspectorResponse,
} from "./api/client";
import { AdapterPlayground } from "./components/AdapterPlayground";
import { ClusterAndCurve } from "./components/ClusterAndCurve";
import { KpiRevenueStrip } from "./components/KpiRevenueStrip";
import { MemoryInspector } from "./components/MemoryInspector";
import { RoiCalculator } from "./components/RoiCalculator";
import { SplitDecisionView } from "./components/SplitDecisionView";

type TabId = "console" | "adapters" | "cluster" | "roi";

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>("console");
  const [kpis, setKpis] = useState<LiveKpisResponse | null>(null);
  const [claims, setClaims] = useState<ClaimQueueItem[]>([]);
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null);
  const [memoryData, setMemoryData] = useState<MemoryInspectorResponse | null>(null);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [refreshingWatchlist, setRefreshingWatchlist] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);

  const loadAll = useCallback(async (selectId?: string) => {
    try {
      setApiError(null);
      const [kpiRes, claimRes, memRes] = await Promise.all([
        api.getLiveKpis("demo-store-in"),
        api.listClaims("demo-store-in"),
        api.getMemoryInspector("demo-store-in"),
      ]);
      setKpis(kpiRes);
      setClaims(claimRes.items);
      setMemoryData(memRes);
      if (selectId) {
        setSelectedEventId(selectId);
      } else if (claimRes.items.length > 0) {
        setSelectedEventId((prev) => prev || claimRes.items[0].event.event_id);
      }
    } catch (err) {
      setApiError(
        err instanceof Error
          ? err.message
          : "Cannot reach ReturnShield backend on http://localhost:8000"
      );
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleRefreshWatchlist = async () => {
    setRefreshingWatchlist(true);
    try {
      await api.refreshWatchlist("demo-store-in");
      const memRes = await api.getMemoryInspector("demo-store-in");
      setMemoryData(memRes);
    } finally {
      setRefreshingWatchlist(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <KpiRevenueStrip
        kpis={kpis}
        onOpenMemoryInspector={() => setInspectorOpen(true)}
      />

      <nav className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-1 px-4 sm:px-6">
          {(
            [
              ["console", "Live Decision Console", ShieldCheck],
              ["adapters", "Plug-and-Play Store Adapters", PlugZap],
              ["cluster", "Account Cluster, Watchlist & Benchmark", Network],
              ["roi", "E-Commerce Revenue & ROI", Calculator],
            ] as const
          ).map(([id, label, Icon]) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setActiveTab(id)}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-semibold transition ${
                  active
                    ? "border-slate-900 text-slate-900"
                    : "border-transparent text-slate-500 hover:text-slate-800"
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            );
          })}
        </div>
      </nav>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {apiError && (
          <div className="mb-4 flex items-center justify-between rounded-lg border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
            <span>
              <strong>Backend notice:</strong> {apiError}
            </span>
            <button
              type="button"
              onClick={() => loadAll()}
              className="inline-flex items-center gap-1 rounded bg-amber-900 px-2.5 py-1 font-medium text-white"
            >
              <Layers className="h-3 w-3" />
              Retry
            </button>
          </div>
        )}

        {activeTab === "console" && (
          <SplitDecisionView
            items={claims}
            selectedEventId={selectedEventId}
            onSelectEvent={setSelectedEventId}
            onReloadQueue={loadAll}
          />
        )}

        {activeTab === "adapters" && <AdapterPlayground />}

        {activeTab === "cluster" && (
          <ClusterAndCurve
            memoryData={memoryData}
            refreshing={refreshingWatchlist}
            onRefreshWatchlist={handleRefreshWatchlist}
          />
        )}

        {activeTab === "roi" && <RoiCalculator />}
      </main>

      <MemoryInspector
        open={inspectorOpen}
        data={memoryData}
        refreshing={refreshingWatchlist}
        onClose={() => setInspectorOpen(false)}
        onRefreshWatchlist={handleRefreshWatchlist}
      />
    </div>
  );
}
