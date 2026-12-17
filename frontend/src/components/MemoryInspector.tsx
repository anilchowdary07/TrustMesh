import { RefreshCw, X, Database, BookOpen } from "lucide-react";
import type { MemoryInspectorResponse } from "../api/client";

interface Props {
  open: boolean;
  data: MemoryInspectorResponse | null;
  refreshing: boolean;
  onClose: () => void;
  onRefreshWatchlist: () => void;
}

export function MemoryInspector({
  open,
  data,
  refreshing,
  onClose,
  onRefreshWatchlist,
}: Props) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]">
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Hindsight Memory Inspector
            </h2>
            <p className="text-xs text-slate-500">
              Bank: <code className="font-mono">{data?.bank_id ?? "—"}</code> · KB:{" "}
              <code className="font-mono">{data?.knowledge_bank_id ?? "—"}</code>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-slate-700" />
                <h3 className="text-sm font-semibold text-slate-900">
                  {data?.watchlist.name ?? "Active Risk Watchlist"} (Mental Model)
                </h3>
              </div>
              <button
                type="button"
                disabled={refreshing}
                onClick={onRefreshWatchlist}
                className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
                {refreshing ? "Refreshing..." : "Refresh Watchlist"}
              </button>
            </div>
            <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-slate-700">
              {data?.watchlist.content || "No watchlist summary generated yet."}
            </p>
            {data?.watchlist.last_refreshed_at && (
              <p className="mt-2 text-[11px] text-slate-400">
                Last refreshed: {data.watchlist.last_refreshed_at}
              </p>
            )}
          </div>

          <div>
            <div className="mb-2.5 flex items-center gap-2">
              <Database className="h-4 w-4 text-slate-700" />
              <h3 className="text-sm font-semibold text-slate-900">
                Recalled Observations &amp; Experiences ({data?.observations.length ?? 0})
              </h3>
            </div>
            <div className="space-y-2.5">
              {(data?.observations ?? []).map((obs) => (
                <div
                  key={obs.id}
                  className="rounded-lg border border-slate-200 bg-white p-3 text-xs"
                >
                  <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-medium text-slate-700">
                      {obs.type || "experience"}
                    </span>
                    <div className="flex items-center gap-2 text-[11px] text-slate-500">
                      {obs.proof_count !== undefined && obs.proof_count !== null && (
                        <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-semibold text-emerald-700">
                          proof_count: {obs.proof_count}
                        </span>
                      )}
                      {obs.mentioned_at && <span>{obs.mentioned_at.slice(0, 10)}</span>}
                    </div>
                  </div>
                  <p className="leading-relaxed text-slate-700">{obs.text}</p>
                  {obs.tags.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {obs.tags.slice(0, 7).map((tag) => (
                        <span
                          key={tag}
                          className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {(!data || data.observations.length === 0) && (
                <p className="rounded-lg border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500">
                  No observations recalled yet. Evaluate or verify claims to populate memory.
                </p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
