import { useCallback, useEffect, useState } from "react";
import { ArrowClockwise } from "@phosphor-icons/react";
import {
  api,
  type ClaimQueueItem,
  type LiveKpisResponse,
  type MemoryInspectorResponse,
} from "./api/client";
import { AdapterPlayground } from "./components/AdapterPlayground";
import { ClusterAndCurve } from "./components/ClusterAndCurve";
import { KpiRevenueStrip, type TabId } from "./components/KpiRevenueStrip";
import { MemoryInspector } from "./components/MemoryInspector";
import { RoiCalculator } from "./components/RoiCalculator";
import { SplitDecisionView } from "./components/SplitDecisionView";

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>("console");
  const [kpis, setKpis] = useState<LiveKpisResponse | null>(null);
  const [claims, setClaims] = useState<ClaimQueueItem[]>([]);
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null);
  const [memoryData, setMemoryData] = useState<MemoryInspectorResponse | null>(null);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [refreshingWatchlist, setRefreshingWatchlist] = useState(false);
  const [loading, setLoading] = useState(true);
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
    } finally {
      setLoading(false);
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
    <div className="flex min-h-dvh flex-col bg-zinc-50 text-zinc-900">
      <KpiRevenueStrip
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        kpis={kpis}
        onOpenMemoryInspector={() => setInspectorOpen(true)}
      />

      <main className="mx-auto w-full max-w-[1360px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
        {apiError && (
          <div className="mb-5 flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
            <span>
              <strong>Backend notice:</strong> {apiError}
            </span>
            <button
              type="button"
              onClick={() => loadAll()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-amber-900 px-3 py-1.5 font-medium text-white hover:bg-amber-800"
            >
              <ArrowClockwise className="h-3.5 w-3.5" />
              Retry
            </button>
          </div>
        )}

        {loading ? (
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="h-[520px] animate-pulse rounded-xl border border-zinc-200 bg-white lg:col-span-4" />
            <div className="h-[520px] animate-pulse rounded-xl border border-zinc-200 bg-white lg:col-span-8" />
          </div>
        ) : (
          <>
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
          </>
        )}
      </main>

      <footer className="border-t border-zinc-200 bg-white/70 py-4 text-xs text-zinc-500">
        <div className="mx-auto flex max-w-[1360px] flex-wrap items-center justify-between gap-2 px-4 sm:px-6 lg:px-8">
          <span>
            ReturnShield · Per-merchant salted HMAC-SHA256 privacy · Powered by Hindsight AI &amp; Groq
          </span>
          <span className="font-mono">
            MIT License · {kpis?.total_decisions ?? 0} evaluated claims
          </span>
        </div>
      </footer>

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
