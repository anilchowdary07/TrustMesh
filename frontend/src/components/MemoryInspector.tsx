import { ArrowClockwise, BookOpen, Database, X } from "@phosphor-icons/react";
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
    <div className="fixed inset-0 z-50 flex justify-end bg-zinc-950/35 backdrop-blur-[2px]">
      <div className="flex h-full w-full max-w-xl flex-col border-l border-zinc-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-zinc-200 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-zinc-900">
              Hindsight Memory Inspector
            </h2>
            <p className="mt-0.5 text-xs text-zinc-500">
              Bank: <code className="font-mono">{data?.bank_id ?? "—"}</code> · KB:{" "}
              <code className="font-mono">{data?.knowledge_bank_id ?? "—"}</code>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-zinc-700" weight="duotone" />
                <h3 className="text-sm font-semibold text-zinc-900">
                  {data?.watchlist.name ?? "Active Risk Watchlist"}
                </h3>
              </div>
              <button
                type="button"
                disabled={refreshing}
                onClick={onRefreshWatchlist}
                className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800 active:scale-[0.98] disabled:opacity-50"
              >
                <ArrowClockwise className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
                {refreshing ? "Refreshing..." : "Refresh watchlist"}
              </button>
            </div>
            <p className="mt-2.5 whitespace-pre-wrap text-xs leading-relaxed text-zinc-700">
              {data?.watchlist.content || "No watchlist summary generated yet."}
            </p>
            {data?.watchlist.last_refreshed_at && (
              <p className="mt-2 font-mono text-xs text-zinc-400">
                Last refreshed: {data.watchlist.last_refreshed_at}
              </p>
            )}
          </div>

          <div>
            <div className="mb-3 flex items-center gap-2">
              <Database className="h-4 w-4 text-zinc-700" weight="duotone" />
              <h3 className="text-sm font-semibold text-zinc-900">
                Recalled observations &amp; experiences ({data?.observations.length ?? 0})
              </h3>
            </div>
            <div className="space-y-2.5">
              {(data?.observations ?? []).map((obs) => (
                <div
                  key={obs.id}
                  className="rounded-xl border border-zinc-200 bg-white p-3.5 text-xs"
                >
                  <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded bg-zinc-100 px-2 py-0.5 font-mono text-xs font-medium text-zinc-700">
                      {obs.type || "experience"}
                    </span>
                    <div className="flex items-center gap-2 text-xs text-zinc-500">
                      {obs.proof_count !== undefined && obs.proof_count !== null && (
                        <span className="rounded border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 font-mono font-semibold text-emerald-800">
                          proof_count: {obs.proof_count}
                        </span>
                      )}
                      {obs.mentioned_at && (
                        <span className="font-mono">{obs.mentioned_at.slice(0, 10)}</span>
                      )}
                    </div>
                  </div>
                  <p className="leading-relaxed text-zinc-700">{obs.text}</p>
                  {obs.tags.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {obs.tags.slice(0, 6).map((tag) => (
                        <span
                          key={tag}
                          className="rounded bg-zinc-100 px-1.5 py-0.5 font-mono text-xs text-zinc-600"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {(!data || data.observations.length === 0) && (
                <p className="rounded-xl border border-dashed border-zinc-200 p-6 text-center text-xs text-zinc-500">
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
