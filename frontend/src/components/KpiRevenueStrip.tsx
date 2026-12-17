import { ShieldCheck, Sparkles, TrendingUp, Layers, AlertTriangle } from "lucide-react";
import type { LiveKpisResponse } from "../api/client";

interface Props {
  kpis: LiveKpisResponse | null;
  onOpenMemoryInspector: () => void;
}

export function KpiRevenueStrip({ kpis, onOpenMemoryInspector }: Props) {
  const modeBadge = kpis?.mode_badge ?? "OFFLINE_FIXTURE_MODE";
  const isLive = modeBadge === "LIVE_HINDSIGHT";

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-900 text-white shadow-sm">
              <ShieldCheck className="h-5 w-5 text-emerald-400" />
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-lg font-semibold tracking-tight text-slate-900">
                  ReturnShield
                </h1>
                <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                  v1.0
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Plug-and-Play Return Fraud Intelligence &amp; Customer Protection
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
                isLive
                  ? "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200"
                  : "bg-amber-50 text-amber-800 ring-1 ring-amber-200"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  isLive ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              {isLive
                ? "LIVE HINDSIGHT"
                : modeBadge === "GROQ_ONLY_DEGRADED"
                  ? "GROQ ONLY (DEGRADED)"
                  : "OFFLINE FIXTURE MODE"}
            </span>

            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
              {kpis?.groq_enabled ? `Groq: ${kpis.groq_model}` : "Groq: Offline Baseline"}
            </span>

            <button
              type="button"
              onClick={onOpenMemoryInspector}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-xs transition hover:bg-slate-50"
            >
              <Layers className="h-3.5 w-3.5 text-slate-500" />
              Memory Inspector
            </button>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Net Loss Prevented (Queue)</span>
              <TrendingUp className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
              ₹{(kpis?.loss_prevented_value ?? 0).toLocaleString("en-IN")}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Claims held in QC_HOLD or MANUAL_REVIEW
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Honest Returns Fast-Tracked</span>
              <ShieldCheck className="h-4 w-4 text-sky-600" />
            </div>
            <div className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
              {kpis?.honest_fast_tracked ?? 0}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Instant refunds (score ≤ 30, zero friction)
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Patterns Learned (Outcomes)</span>
              <Sparkles className="h-4 w-4 text-amber-600" />
            </div>
            <div className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
              {kpis?.patterns_learned ?? 0}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Verified outcomes retained to Hindsight
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Active De-Biased SKUs</span>
              <AlertTriangle className="h-4 w-4 text-indigo-600" />
            </div>
            <div className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
              {kpis?.active_debias_skus ?? 0}
            </div>
            <div className="mt-0.5 truncate text-[11px] text-slate-500">
              {kpis?.debias_sku_list?.length
                ? kpis.debias_sku_list.join(", ")
                : "No bad-batch SKUs flagged yet"}
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
