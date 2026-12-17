import {
  Database,
  Fingerprint,
  Lightning,
  SlidersHorizontal,
  Sparkle,
  TrendUp,
  Vault,
} from "@phosphor-icons/react";
import type { LiveKpisResponse } from "../api/client";

export type TabId = "console" | "adapters" | "cluster" | "roi";

interface Props {
  activeTab: TabId;
  onSelectTab: (tab: TabId) => void;
  kpis: LiveKpisResponse | null;
  onOpenMemoryInspector: () => void;
}

const TABS: Array<{ id: TabId; label: string; Icon: typeof Vault }> = [
  { id: "console", label: "Decision Console", Icon: Fingerprint },
  { id: "adapters", label: "Store Adapters", Icon: Lightning },
  { id: "cluster", label: "Cluster & Watchlist", Icon: Database },
  { id: "roi", label: "Revenue & ROI", Icon: SlidersHorizontal },
];

export function KpiRevenueStrip({
  activeTab,
  onSelectTab,
  kpis,
  onOpenMemoryInspector,
}: Props) {
  const modeBadge = kpis?.mode_badge ?? "OFFLINE_FIXTURE_MODE";
  const isLive = modeBadge === "LIVE_HINDSIGHT";

  return (
    <>
      <header className="sticky top-0 z-30 border-b border-zinc-200/90 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1360px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-zinc-900 text-emerald-400">
                <Vault className="h-5 w-5" weight="duotone" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-base font-semibold tracking-tight text-zinc-900">
                    ReturnShield
                  </span>
                  <span className="rounded border border-zinc-200 bg-zinc-100 px-1.5 py-0.5 font-mono text-xs font-medium text-zinc-600">
                    v1.0
                  </span>
                </div>
                <p className="hidden text-xs text-zinc-500 sm:block">
                  Return fraud intelligence &amp; honest buyer protection
                </p>
              </div>
            </div>

            <nav
              aria-label="Primary workspace navigation"
              className="hidden items-center gap-1 rounded-lg border border-zinc-200/80 bg-zinc-100/70 p-1 md:flex"
            >
              {TABS.map(({ id, label, Icon }) => {
                const active = activeTab === id;
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => onSelectTab(id)}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 ${
                      active
                        ? "bg-white text-zinc-900 shadow-xs"
                        : "text-zinc-600 hover:text-zinc-900"
                    }`}
                  >
                    <Icon className="h-4 w-4" weight={active ? "duotone" : "regular"} />
                    {label}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            <span
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium ${
                isLive
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "border-amber-200 bg-amber-50 text-amber-800"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  isLive ? "bg-emerald-600" : "bg-amber-500"
                }`}
              />
              {isLive
                ? "Live Hindsight"
                : modeBadge === "GROQ_ONLY_DEGRADED"
                  ? "Groq Only"
                  : "Offline Fixture Mode"}
            </span>

            <span className="hidden rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 font-mono text-xs text-zinc-600 xl:inline-flex">
              {kpis?.groq_enabled ? kpis.groq_model : "offline-baseline"}
            </span>

            <button
              type="button"
              onClick={onOpenMemoryInspector}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm font-medium text-zinc-800 transition duration-200 hover:bg-zinc-50 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
            >
              <Database className="h-4 w-4 text-zinc-600" weight="regular" />
              Memory Inspector
            </button>
          </div>
        </div>

        {/* Mobile navigation row */}
        <nav
          aria-label="Mobile workspace navigation"
          className="flex gap-1 overflow-x-auto border-t border-zinc-100 px-4 py-2 md:hidden"
        >
          {TABS.map(({ id, label, Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => onSelectTab(id)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? "bg-zinc-900 text-white"
                    : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"
                }`}
              >
                <Icon className="h-3.5 w-3.5" weight="regular" />
                {label}
              </button>
            );
          })}
        </nav>
      </header>

      <section
        aria-label="Cumulative queue impact"
        className="mx-auto max-w-[1360px] px-4 pt-5 sm:px-6 lg:px-8"
      >
        <div className="grid grid-cols-1 divide-y divide-zinc-200 rounded-xl border border-zinc-200 bg-white sm:grid-cols-2 sm:divide-y-0 lg:grid-cols-4 lg:divide-x">
          <div className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
              <span>Net loss prevented</span>
              <TrendUp className="h-4 w-4 text-emerald-700" weight="regular" />
            </div>
            <div className="mt-1.5 text-2xl font-semibold tracking-tight text-zinc-900 tabular-nums">
              ₹{(kpis?.loss_prevented_value ?? 0).toLocaleString("en-IN")}
            </div>
            <p className="mt-0.5 text-xs text-zinc-500">
              Held in QC Hold or Manual Review
            </p>
          </div>

          <div className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
              <span>Honest returns fast tracked</span>
              <Vault className="h-4 w-4 text-emerald-700" weight="regular" />
            </div>
            <div className="mt-1.5 text-2xl font-semibold tracking-tight text-zinc-900 tabular-nums">
              {kpis?.honest_fast_tracked ?? 0}
            </div>
            <p className="mt-0.5 text-xs text-zinc-500">
              Instant refund under score 30
            </p>
          </div>

          <div className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
              <span>Verified outcomes retained</span>
              <Sparkle className="h-4 w-4 text-zinc-600" weight="regular" />
            </div>
            <div className="mt-1.5 text-2xl font-semibold tracking-tight text-zinc-900 tabular-nums">
              {kpis?.patterns_learned ?? 0}
            </div>
            <p className="mt-0.5 text-xs text-zinc-500">
              Closed loop facts inside Hindsight
            </p>
          </div>

          <div className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
              <span>Protected bad batch SKUs</span>
              <Fingerprint className="h-4 w-4 text-zinc-600" weight="regular" />
            </div>
            <div className="mt-1.5 text-2xl font-semibold tracking-tight text-zinc-900 tabular-nums">
              {kpis?.active_debias_skus ?? 0}
            </div>
            <p className="mt-0.5 truncate font-mono text-xs text-zinc-500">
              {kpis?.debias_sku_list?.length
                ? kpis.debias_sku_list.join(", ")
                : "No supplier batch flags"}
            </p>
          </div>
        </div>
      </section>
    </>
  );
}
