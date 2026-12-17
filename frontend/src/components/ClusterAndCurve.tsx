import { useEffect, useState } from "react";
import { RefreshCw, Network, BarChart3, Terminal } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, type MemoryInspectorResponse } from "../api/client";

interface Props {
  memoryData: MemoryInspectorResponse | null;
  refreshing: boolean;
  onRefreshWatchlist: () => void;
}

interface BenchmarkResultShape {
  dataset?: string;
  events_evaluated?: number;
  stateless_baseline?: {
    precision: number;
    recall: number;
    f1: number;
    false_positives: number;
    net_saved: number;
  };
  returnshield_hindsight?: {
    precision: number;
    recall: number;
    f1: number;
    false_positives: number;
    net_saved: number;
  };
  learning_curve?: Array<{
    window: string;
    stateless_f1: number;
    returnshield_f1: number;
  }>;
}

export function ClusterAndCurve({
  memoryData,
  refreshing,
  onRefreshWatchlist,
}: Props) {
  const [benchStatus, setBenchStatus] = useState<"loading" | "ready" | "not_run">("loading");
  const [benchMsg, setBenchMsg] = useState("");
  const [benchCmds, setBenchCmds] = useState<string[]>([]);
  const [benchResult, setBenchResult] = useState<BenchmarkResultShape | null>(null);

  useEffect(() => {
    api
      .getLatestBenchmark()
      .then((res) => {
        if (res.status === "ready" && res.result) {
          setBenchStatus("ready");
          setBenchResult(res.result as BenchmarkResultShape);
        } else {
          setBenchStatus("not_run");
          setBenchMsg(res.message || "Benchmark not run yet.");
          setBenchCmds(res.commands || []);
        }
      })
      .catch(() => setBenchStatus("not_run"));
  }, []);

  const nodes = memoryData?.cluster_graph.nodes ?? [];
  const edges = memoryData?.cluster_graph.edges ?? [];
  const orderNodes = nodes.filter((n) => n.kind === "order").slice(0, 10);
  const entityNodes = nodes.filter((n) => n.kind !== "order").slice(0, 14);

  const posMap = new Map<string, { x: number; y: number }>();
  orderNodes.forEach((n, idx) => {
    posMap.set(n.id, { x: 110, y: 40 + idx * 42 });
  });
  entityNodes.forEach((n, idx) => {
    posMap.set(n.id, { x: 470, y: 34 + idx * 31 });
  });

  const comparisonChartData =
    benchResult?.stateless_baseline && benchResult?.returnshield_hindsight
      ? [
          {
            metric: "Recall",
            Stateless: Number((benchResult.stateless_baseline.recall * 100).toFixed(1)),
            ReturnShield: Number((benchResult.returnshield_hindsight.recall * 100).toFixed(1)),
          },
          {
            metric: "Precision",
            Stateless: Number((benchResult.stateless_baseline.precision * 100).toFixed(1)),
            ReturnShield: Number(
              (benchResult.returnshield_hindsight.precision * 100).toFixed(1)
            ),
          },
          {
            metric: "F1",
            Stateless: Number((benchResult.stateless_baseline.f1 * 100).toFixed(1)),
            ReturnShield: Number((benchResult.returnshield_hindsight.f1 * 100).toFixed(1)),
          },
        ]
      : [];

  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-12">
        {/* Account Cluster Graph rendered from Hindsight / persisted entity links */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 lg:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Network className="h-4 w-4 text-slate-700" />
              <h2 className="text-sm font-semibold text-slate-900">
                Hashed Entity Cluster Graph
              </h2>
            </div>
            <div className="flex flex-wrap gap-2 text-[10px]">
              <span className="rounded bg-rose-50 px-2 py-0.5 font-semibold text-rose-700">
                Confirmed Fraud Link
              </span>
              <span className="rounded bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                Clean / Protected
              </span>
              <span className="rounded bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-700">
                SKU / Entity Hub
              </span>
            </div>
          </div>

          <div className="overflow-x-auto rounded-lg border border-slate-100 bg-slate-50/70">
            <svg viewBox="0 0 620 460" className="h-[360px] w-full min-w-[520px]">
              {edges.map((edge, idx) => {
                const a = posMap.get(edge.source);
                const b = posMap.get(edge.target);
                if (!a || !b) return null;
                const stroke =
                  edge.outcome === "CONFIRMED_FRAUD"
                    ? "#e11d48"
                    : edge.outcome === "GENUINE_DEFECT" || edge.outcome === "GENUINE_RETURN"
                      ? "#059669"
                      : "#cbd5e1";
                return (
                  <line
                    key={`${edge.source}-${edge.target}-${idx}`}
                    x1={a.x + 65}
                    y1={a.y}
                    x2={b.x - 10}
                    y2={b.y}
                    stroke={stroke}
                    strokeWidth={edge.outcome === "CONFIRMED_FRAUD" ? 2 : 1.2}
                    strokeOpacity={0.75}
                  />
                );
              })}

              {orderNodes.map((n) => {
                const p = posMap.get(n.id)!;
                const fill =
                  n.outcome === "CONFIRMED_FRAUD" || n.band === "MANUAL_REVIEW"
                    ? "#ffe4e6"
                    : n.band === "TRUSTED_FAST_TRACK"
                      ? "#d1fae5"
                      : "#f1f5f9";
                const stroke =
                  n.outcome === "CONFIRMED_FRAUD" || n.band === "MANUAL_REVIEW"
                    ? "#be123c"
                    : "#64748b";
                return (
                  <g key={n.id} transform={`translate(${p.x - 75}, ${p.y - 13})`}>
                    <rect
                      width="140"
                      height="26"
                      rx="6"
                      fill={fill}
                      stroke={stroke}
                      strokeWidth="1.2"
                    />
                    <text
                      x="8"
                      y="17"
                      fontSize="10"
                      fontFamily="monospace"
                      fontWeight="600"
                      fill="#0f172a"
                    >
                      {n.label} ({n.score ?? "—"})
                    </text>
                  </g>
                );
              })}

              {entityNodes.map((n) => {
                const p = posMap.get(n.id)!;
                return (
                  <g key={n.id} transform={`translate(${p.x - 10}, ${p.y - 11})`}>
                    <rect
                      width="150"
                      height="22"
                      rx="11"
                      fill="#ffffff"
                      stroke="#94a3b8"
                      strokeWidth="1"
                    />
                    <text
                      x="10"
                      y="14"
                      fontSize="9.5"
                      fontFamily="monospace"
                      fill="#334155"
                    >
                      {n.label.slice(0, 21)}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        </div>

        {/* Active Risk Watchlist Mental Model */}
        <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-4 lg:col-span-5">
          <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Active Risk Watchlist (Mental Model)
              </h2>
              <p className="text-[11px] text-slate-500">
                Manual-refresh Hindsight Mental Model
              </p>
            </div>
            <button
              type="button"
              disabled={refreshing}
              onClick={onRefreshWatchlist}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
              {refreshing ? "Refreshing..." : "Refresh Watchlist"}
            </button>
          </div>

          <div className="mt-3 flex-1 overflow-y-auto rounded-lg bg-slate-50 p-3.5 text-xs leading-relaxed text-slate-700">
            <pre className="whitespace-pre-wrap font-sans">
              {memoryData?.watchlist.content || "No watchlist summary generated yet."}
            </pre>
          </div>
        </div>
      </div>

      {/* Real-Data Benchmark Scorecard (Honest empty state until executed) */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="mb-3 flex items-center gap-2">
          <BarChart3 className="h-4 w-4 text-slate-700" />
          <h2 className="text-sm font-semibold text-slate-900">
            Real-Data Benchmark Scorecard (IEEE-CIS / UCI Online Retail II)
          </h2>
        </div>

        {benchStatus === "ready" && benchResult ? (
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={comparisonChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="metric" fontSize={12} />
                  <YAxis unit="%" fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="Stateless" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="ReturnShield" fill="#0f172a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={benchResult.learning_curve ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="window" fontSize={12} />
                  <YAxis fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="stateless_f1"
                    name="Stateless F1"
                    stroke="#94a3b8"
                    strokeWidth={2}
                  />
                  <Line
                    type="monotone"
                    dataKey="returnshield_f1"
                    name="ReturnShield F1"
                    stroke="#059669"
                    strokeWidth={2.5}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        ) : (
          <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-5">
            <div className="flex items-start gap-3">
              <Terminal className="mt-0.5 h-5 w-5 text-slate-500" />
              <div>
                <h3 className="text-xs font-semibold text-slate-900">
                  Benchmark Not Run Yet (Zero Fabricated Charts)
                </h3>
                <p className="mt-1 text-xs text-slate-600">{benchMsg}</p>
                {benchCmds.length > 0 && (
                  <pre className="mt-2.5 overflow-x-auto rounded bg-slate-900 p-3 font-mono text-[11px] text-emerald-300">
                    {benchCmds.join("\n")}
                  </pre>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
