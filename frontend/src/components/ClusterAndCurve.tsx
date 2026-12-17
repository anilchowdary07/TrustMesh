import { useEffect, useState } from "react";
import { ArrowClockwise, ChartBar, GitBranch, TerminalWindow } from "@phosphor-icons/react";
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
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);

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
    posMap.set(n.id, { x: 100, y: 38 + idx * 42 });
  });
  entityNodes.forEach((n, idx) => {
    posMap.set(n.id, { x: 470, y: 32 + idx * 31 });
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
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Account Cluster Graph */}
        <div className="rounded-xl border border-zinc-200 bg-white p-5 lg:col-span-7">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <GitBranch className="h-4 w-4 text-zinc-700" weight="duotone" />
              <h2 className="text-sm font-semibold text-zinc-900">
                Hashed entity cluster graph
              </h2>
            </div>
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="rounded border border-rose-200 bg-rose-50 px-2 py-0.5 font-medium text-rose-800">
                Fraud link
              </span>
              <span className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800">
                Protected / clean
              </span>
              <span className="rounded border border-zinc-200 bg-zinc-50 px-2 py-0.5 font-medium text-zinc-600">
                Entity / SKU
              </span>
            </div>
          </div>

          <div className="overflow-x-auto rounded-lg border border-zinc-200/80 bg-zinc-50/70">
            <svg viewBox="0 0 640 460" className="h-[370px] w-full min-w-[520px]">
              {edges.map((edge, idx) => {
                const a = posMap.get(edge.source);
                const b = posMap.get(edge.target);
                if (!a || !b) return null;
                const isHighlighted =
                  hoveredNode === edge.source || hoveredNode === edge.target;
                const stroke =
                  edge.outcome === "CONFIRMED_FRAUD"
                    ? "#e11d48"
                    : edge.outcome === "GENUINE_DEFECT" || edge.outcome === "GENUINE_RETURN"
                      ? "#059669"
                      : "#a1a1aa";
                const x1 = a.x + 70;
                const y1 = a.y;
                const x2 = b.x - 10;
                const y2 = b.y;
                const cx = (x1 + x2) / 2;
                return (
                  <path
                    key={`${edge.source}-${edge.target}-${idx}`}
                    d={`M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`}
                    fill="none"
                    stroke={stroke}
                    strokeWidth={isHighlighted ? 2.4 : edge.outcome === "CONFIRMED_FRAUD" ? 1.8 : 1.1}
                    strokeOpacity={hoveredNode && !isHighlighted ? 0.2 : 0.75}
                  />
                );
              })}

              {orderNodes.map((n) => {
                const p = posMap.get(n.id)!;
                const fill =
                  n.outcome === "CONFIRMED_FRAUD" || n.band === "MANUAL_REVIEW"
                    ? "#ffe4e6"
                    : n.band === "TRUSTED_FAST_TRACK"
                      ? "#ecfdf5"
                      : "#ffffff";
                const stroke =
                  n.outcome === "CONFIRMED_FRAUD" || n.band === "MANUAL_REVIEW"
                    ? "#be123c"
                    : "#71717a";
                return (
                  <g
                    key={n.id}
                    transform={`translate(${p.x - 80}, ${p.y - 13})`}
                    onMouseEnter={() => setHoveredNode(n.id)}
                    onMouseLeave={() => setHoveredNode(null)}
                    className="cursor-pointer"
                  >
                    <rect
                      width="150"
                      height="26"
                      rx="6"
                      fill={fill}
                      stroke={stroke}
                      strokeWidth="1.1"
                    />
                    <text
                      x="8"
                      y="17"
                      fontSize="10"
                      fontFamily="Geist Mono, monospace"
                      fontWeight="600"
                      fill="#18181b"
                    >
                      {n.label} ({n.score ?? "—"})
                    </text>
                  </g>
                );
              })}

              {entityNodes.map((n) => {
                const p = posMap.get(n.id)!;
                return (
                  <g
                    key={n.id}
                    transform={`translate(${p.x - 10}, ${p.y - 11})`}
                    onMouseEnter={() => setHoveredNode(n.id)}
                    onMouseLeave={() => setHoveredNode(null)}
                    className="cursor-pointer"
                  >
                    <rect
                      width="160"
                      height="22"
                      rx="6"
                      fill="#ffffff"
                      stroke="#d4d4d8"
                      strokeWidth="1"
                    />
                    <text
                      x="8"
                      y="14"
                      fontSize="10"
                      fontFamily="Geist Mono, monospace"
                      fill="#3f3f46"
                    >
                      {n.label.slice(0, 22)}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        </div>

        {/* Active Risk Watchlist Mental Model */}
        <div className="flex flex-col rounded-xl border border-zinc-200 bg-white p-5 lg:col-span-5">
          <div className="flex items-center justify-between gap-2 border-b border-zinc-100 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-zinc-900">
                Active risk watchlist
              </h2>
              <p className="text-xs text-zinc-500">
                Manual-refresh Hindsight Mental Model
              </p>
            </div>
            <button
              type="button"
              disabled={refreshing}
              onClick={onRefreshWatchlist}
              className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-2 text-xs font-semibold text-white transition hover:bg-zinc-800 active:scale-[0.98] disabled:opacity-50"
            >
              <ArrowClockwise className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
              {refreshing ? "Refreshing..." : "Refresh watchlist"}
            </button>
          </div>

          <div className="mt-3 flex-1 overflow-y-auto rounded-lg border border-zinc-200/80 bg-zinc-50 p-4 text-xs leading-relaxed text-zinc-700">
            <pre className="whitespace-pre-wrap font-sans">
              {memoryData?.watchlist.content || "No watchlist summary generated yet."}
            </pre>
          </div>
        </div>
      </div>

      {/* Real-Data Benchmark Scorecard */}
      <div className="rounded-xl border border-zinc-200 bg-white p-5">
        <div className="mb-3 flex items-center gap-2">
          <ChartBar className="h-4 w-4 text-zinc-700" weight="duotone" />
          <h2 className="text-sm font-semibold text-zinc-900">
            Real data benchmark scorecard (IEEE-CIS / UCI Online Retail II)
          </h2>
        </div>

        {benchStatus === "ready" && benchResult ? (
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={comparisonChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" />
                  <XAxis dataKey="metric" fontSize={12} />
                  <YAxis unit="%" fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="Stateless" fill="#a1a1aa" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="ReturnShield" fill="#18181b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={benchResult.learning_curve ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" />
                  <XAxis dataKey="window" fontSize={12} />
                  <YAxis fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="stateless_f1"
                    name="Stateless F1"
                    stroke="#a1a1aa"
                    strokeWidth={2}
                  />
                  <Line
                    type="monotone"
                    dataKey="returnshield_f1"
                    name="ReturnShield F1"
                    stroke="#047857"
                    strokeWidth={2.5}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        ) : (
          <div className="rounded-lg border border-dashed border-zinc-300 bg-zinc-50 p-5">
            <div className="flex items-start gap-3">
              <TerminalWindow className="mt-0.5 h-5 w-5 text-zinc-500" weight="regular" />
              <div>
                <h3 className="text-xs font-semibold text-zinc-900">
                  Benchmark not run yet (zero fabricated charts)
                </h3>
                <p className="mt-1 text-xs text-zinc-600">{benchMsg}</p>
                {benchCmds.length > 0 && (
                  <pre className="mt-3 overflow-x-auto rounded-lg border border-zinc-200 bg-white p-3 font-mono text-xs text-zinc-800">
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
