import { useMemo, useState } from "react";
import {
  CheckCircle,
  Fingerprint,
  Flask,
  Scales,
  ShieldCheck,
  ShieldWarning,
  UploadSimple,
  UserCheck,
  WarningOctagon,
  X,
} from "@phosphor-icons/react";
import {
  api,
  type ActionBand,
  type ClaimQueueItem,
  type DecisionResult,
  type DispositionMode,
  type OutcomeLabel,
} from "../api/client";
import { getBrowserFingerprint } from "../lib/fingerprint";

interface Props {
  items: ClaimQueueItem[];
  selectedEventId: string | null;
  onSelectEvent: (eventId: string) => void;
  onReloadQueue: (selectEventId?: string) => Promise<void>;
}

type QueueFilter = "all" | "flagged" | "protected";

const BAND_META: Record<
  ActionBand,
  { badge: string; barColor: string; label: string }
> = {
  TRUSTED_FAST_TRACK: {
    badge: "border-emerald-200 bg-emerald-50 text-emerald-800",
    barColor: "bg-emerald-600",
    label: "Trusted Fast Track",
  },
  SOFT_VERIFY: {
    badge: "border-sky-200 bg-sky-50 text-sky-800",
    barColor: "bg-sky-600",
    label: "Soft Verify",
  },
  QC_HOLD: {
    badge: "border-amber-200 bg-amber-50 text-amber-900",
    barColor: "bg-amber-500",
    label: "QC Hold",
  },
  MANUAL_REVIEW: {
    badge: "border-rose-200 bg-rose-50 text-rose-800",
    barColor: "bg-rose-600",
    label: "Manual Review",
  },
};

function cleanNarrativeLines(text: string): string[] {
  return text
    .replace(/\*\*/g, "")
    .replace(/^#{1,4}\s*/gm, "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

export function SplitDecisionView({
  items,
  selectedEventId,
  onSelectEvent,
  onReloadQueue,
}: Props) {
  const [filter, setFilter] = useState<QueueFilter>("all");
  const [disposition, setDisposition] = useState<DispositionMode>("investigator");
  const [overrideDecision, setOverrideDecision] = useState<DecisionResult | null>(null);
  const [switchingMode, setSwitchingMode] = useState(false);
  const [outcomeSaving, setOutcomeSaving] = useState<OutcomeLabel | null>(null);
  const [statusBanner, setStatusBanner] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  // "Try to Scam It" live browser fingerprint modal state
  const [scamModalOpen, setScamModalOpen] = useState(false);
  const [fpId, setFpId] = useState<string>("");
  const [fpSource, setFpSource] = useState<string>("web_fingerprintjs");
  const [liveForm, setLiveForm] = useState({
    customer_email: "alias.buyer@example.in",
    phone: "+91-9876500112",
    shipping_address: "42 MG Road, Sector 5, Gurugram",
    sku: "SKU-910-EARBUDS",
    value: 3499,
    dispatch_weight_g: 320,
    return_weight_g: 45,
    reason_code: "ITEM_MISSING",
    review_text: "Box arrived sealed but earbuds case was missing inside.",
    image_base64: "",
  });
  const [submittingLive, setSubmittingLive] = useState(false);

  const filteredItems = useMemo(() => {
    if (filter === "flagged") {
      return items.filter(
        (i) =>
          i.decision?.band === "MANUAL_REVIEW" || i.decision?.band === "QC_HOLD"
      );
    }
    if (filter === "protected") {
      return items.filter((i) => (i.decision?.protection_badges.length ?? 0) > 0);
    }
    return items;
  }, [items, filter]);

  const selected =
    filteredItems.find((i) => i.event.event_id === selectedEventId) ??
    items.find((i) => i.event.event_id === selectedEventId) ??
    filteredItems[0] ??
    null;

  const activeDecision =
    overrideDecision && overrideDecision.event_id === selected?.event.event_id
      ? overrideDecision
      : selected?.decision ?? null;

  const handleSelect = (eventId: string) => {
    setOverrideDecision(null);
    setStatusBanner(null);
    setErrorBanner(null);
    onSelectEvent(eventId);
  };

  const handleToggleDisposition = async (mode: DispositionMode) => {
    setDisposition(mode);
    if (!selected) return;
    setSwitchingMode(true);
    setErrorBanner(null);
    try {
      const updated = await api.evaluateClaim(selected.event, mode);
      setOverrideDecision(updated);
    } catch (err) {
      setErrorBanner(
        err instanceof Error ? err.message : "Could not switch disposition mode."
      );
    } finally {
      setSwitchingMode(false);
    }
  };

  const handleMarkOutcome = async (outcome: OutcomeLabel) => {
    if (!selected) return;
    setOutcomeSaving(outcome);
    setStatusBanner(null);
    setErrorBanner(null);
    try {
      const res = await api.recordOutcome(
        selected.event.event_id,
        selected.event.merchant_id,
        outcome,
        `Verified via ReturnShield console as ${outcome}.`
      );
      setStatusBanner(res.message);
      setOverrideDecision(null);
      await onReloadQueue(selected.event.event_id);
    } catch (err) {
      setErrorBanner(
        err instanceof Error ? err.message : "Failed to persist verified outcome."
      );
    } finally {
      setOutcomeSaving(null);
    }
  };

  const openScamModal = async () => {
    setScamModalOpen(true);
    const fp = await getBrowserFingerprint();
    setFpId(fp.visitorId);
    setFpSource(fp.source);
  };

  const handleImageUpload = (file: File | undefined) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setLiveForm((prev) => ({ ...prev, image_base64: reader.result as string }));
      }
    };
    reader.readAsDataURL(file);
  };

  const handleSubmitLiveTest = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingLive(true);
    setErrorBanner(null);
    try {
      const dec = await api.submitLiveTest({
        merchant_id: "demo-store-in",
        ...liveForm,
        browser_visitor_id: fpId || "fp_browser_fallback",
        device_source: fpSource,
        disposition_mode: disposition,
        image_base64: liveForm.image_base64 || null,
      });
      setScamModalOpen(false);
      setOverrideDecision(dec);
      setStatusBanner(
        `Evaluated live browser claim ${dec.order_id} (${dec.score}/100 · ${dec.band}).`
      );
      await onReloadQueue(dec.event_id);
    } catch (err) {
      setErrorBanner(
        err instanceof Error ? err.message : "Live claim evaluation failed."
      );
    } finally {
      setSubmittingLive(false);
    }
  };

  const bandMeta = activeDecision ? BAND_META[activeDecision.band] : BAND_META.SOFT_VERIFY;
  const narrativeLines = activeDecision
    ? cleanNarrativeLines(activeDecision.hindsight_narrative)
    : [];

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Left Rail: Queue */}
      <aside className="flex flex-col rounded-xl border border-zinc-200 bg-white lg:col-span-4">
        <div className="border-b border-zinc-200 p-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-zinc-900">Return claims queue</h2>
              <p className="text-xs text-zinc-500">
                {filteredItems.length} of {items.length} chronological events
              </p>
            </div>
            <button
              type="button"
              onClick={openScamModal}
              className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-2 text-xs font-semibold text-white transition duration-200 hover:bg-zinc-800 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
            >
              <Flask className="h-3.5 w-3.5 text-emerald-400" weight="duotone" />
              Test live claim
            </button>
          </div>

          <div className="mt-3 flex gap-1.5">
            {(
              [
                ["all", "All"],
                ["flagged", "Flagged"],
                ["protected", "Protected"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setFilter(key)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  filter === key
                    ? "bg-zinc-900 text-white"
                    : "bg-zinc-100 text-zinc-600 hover:bg-zinc-200"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="max-h-[700px] divide-y divide-zinc-100 overflow-y-auto">
          {filteredItems.map(({ event, decision, verified_outcome }) => {
            const isSelected = selected?.event.event_id === event.event_id;
            const band = decision?.band ?? "SOFT_VERIFY";
            const meta = BAND_META[band];
            return (
              <button
                key={event.event_id}
                type="button"
                onClick={() => handleSelect(event.event_id)}
                className={`w-full px-4 py-3.5 text-left transition duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-emerald-600 ${
                  isSelected
                    ? "bg-zinc-100/90"
                    : "hover:bg-zinc-50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-zinc-900">
                    {event.order.order_id}
                  </span>
                  <span
                    className={`rounded border px-2 py-0.5 text-xs font-medium ${meta.badge}`}
                  >
                    {meta.label}
                  </span>
                </div>

                <div className="mt-1.5 flex items-center justify-between text-xs text-zinc-600">
                  <span className="truncate">
                    {event.order.sku} · ₹{event.order.value.toLocaleString("en-IN")}
                  </span>
                  <span className="font-mono font-semibold text-zinc-900 tabular-nums">
                    {decision?.score ?? "—"}/100
                  </span>
                </div>

                <div className="mt-2 flex flex-wrap items-center gap-1.5">
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5 font-mono text-xs text-zinc-600">
                    {event.data_origin === "synthetic_demo"
                      ? "demo"
                      : event.data_origin}
                  </span>
                  {verified_outcome && (
                    <span className="rounded bg-zinc-200/80 px-1.5 py-0.5 font-mono text-xs font-medium text-zinc-800">
                      {verified_outcome.outcome}
                    </span>
                  )}
                  {(decision?.protection_badges.length ?? 0) > 0 && (
                    <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-xs font-medium text-emerald-800">
                      Protected
                    </span>
                  )}
                </div>
              </button>
            );
          })}

          {filteredItems.length === 0 && (
            <div className="p-8 text-center text-xs text-zinc-500">
              No claims match the selected filter.
            </div>
          )}
        </div>
      </aside>

      {/* Right Workspace: Split Decision */}
      <section className="space-y-5 lg:col-span-8">
        {statusBanner && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-900">
            {statusBanner}
          </div>
        )}
        {errorBanner && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-900">
            {errorBanner}
          </div>
        )}

        {selected && activeDecision ? (
          <>
            {/* Order Context + Disposition Switch */}
            <div className="rounded-xl border border-zinc-200 bg-white p-5">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-mono text-lg font-semibold tracking-tight text-zinc-900">
                      {selected.event.order.order_id}
                    </h2>
                    <span className="rounded border border-zinc-200 bg-zinc-50 px-2 py-0.5 font-mono text-xs text-zinc-700">
                      {selected.event.order.sku}
                    </span>
                    <span className="rounded border border-zinc-200 bg-zinc-50 px-2 py-0.5 font-mono text-xs text-zinc-600">
                      {selected.event.identity_hashes.customer_hash.slice(0, 14)}
                    </span>
                  </div>
                  <p className="max-w-2xl text-sm text-zinc-600">
                    “{selected.event.claim.review_text || "No claim statement provided."}”
                  </p>
                </div>

                <div className="inline-flex rounded-lg border border-zinc-200 bg-zinc-100/80 p-1">
                  <button
                    type="button"
                    disabled={switchingMode}
                    onClick={() => handleToggleDisposition("investigator")}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition duration-200 ${
                      disposition === "investigator"
                        ? "bg-white text-zinc-900 shadow-xs"
                        : "text-zinc-600 hover:text-zinc-900"
                    }`}
                  >
                    <ShieldWarning className="h-3.5 w-3.5" weight="regular" />
                    Investigator
                  </button>
                  <button
                    type="button"
                    disabled={switchingMode}
                    onClick={() => handleToggleDisposition("support")}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition duration-200 ${
                      disposition === "support"
                        ? "bg-white text-zinc-900 shadow-xs"
                        : "text-zinc-600 hover:text-zinc-900"
                    }`}
                  >
                    <UserCheck className="h-3.5 w-3.5" weight="regular" />
                    Support
                  </button>
                </div>
              </div>

              {/* 4-Band Risk Meter */}
              <div className="mt-5 rounded-lg border border-zinc-200/80 bg-zinc-50/70 p-3.5">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-medium text-zinc-600">
                    Composite risk ladder (0–100)
                  </span>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-semibold text-zinc-900 tabular-nums">
                      {activeDecision.score}/100
                    </span>
                    <span
                      className={`rounded border px-2 py-0.5 text-xs font-semibold ${bandMeta.badge}`}
                    >
                      {activeDecision.band}
                    </span>
                  </div>
                </div>
                <div className="relative mt-2.5 h-2.5 w-full overflow-hidden rounded-full bg-zinc-200">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${bandMeta.barColor}`}
                    style={{ width: `${Math.max(4, activeDecision.score)}%` }}
                  />
                </div>
                <div className="mt-1.5 flex justify-between font-mono text-xs text-zinc-500">
                  <span>0–30 Fast Track</span>
                  <span>31–60 Soft Verify</span>
                  <span>61–80 QC Hold</span>
                  <span>81–100 Manual Review</span>
                </div>
              </div>
            </div>

            {/* Side-by-Side Comparison */}
            <div className="grid gap-5 md:grid-cols-2">
              {/* Left: Stateless AI */}
              <article className="flex flex-col rounded-xl border border-zinc-200 bg-white p-5">
                <div className="flex items-center justify-between border-b border-zinc-100 pb-3">
                  <h3 className="text-sm font-semibold text-zinc-700">
                    Stateless AI baseline
                  </h3>
                  <span className="rounded bg-zinc-100 px-2 py-0.5 font-mono text-xs text-zinc-600">
                    {activeDecision.stateless_ai_comparison.provider}
                  </span>
                </div>

                <div className="mt-4">
                  <div className="inline-flex items-center gap-1.5 rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 font-mono text-xs font-semibold text-zinc-800">
                    <WarningOctagon className="h-3.5 w-3.5 text-zinc-500" weight="regular" />
                    {activeDecision.stateless_ai_comparison.decision}
                  </div>
                  <p className="mt-3 text-sm leading-relaxed text-zinc-600">
                    {activeDecision.stateless_ai_comparison.reason}
                  </p>
                </div>

                <div className="mt-auto pt-5">
                  <div className="rounded-lg border border-zinc-200/80 bg-zinc-50 p-3.5">
                    <div className="text-xs font-semibold text-zinc-700">
                      Single-event blind spots
                    </div>
                    <ul className="mt-2 space-y-1.5 text-xs text-zinc-500">
                      {activeDecision.stateless_ai_comparison.blind_spots.map((b) => (
                        <li key={b} className="leading-relaxed">
                          • {b}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </article>

              {/* Right: ReturnShield + Hindsight */}
              <article className="flex flex-col rounded-xl border border-zinc-300 bg-white p-5 shadow-xs">
                <div className="flex items-center justify-between border-b border-zinc-100 pb-3">
                  <h3 className="text-sm font-semibold text-zinc-900">
                    ReturnShield + Hindsight
                  </h3>
                  <span className="font-mono text-xs text-zinc-500 tabular-nums">
                    {activeDecision.recalled_memory_count} recalled ·{" "}
                    {activeDecision.latency_ms}ms
                  </span>
                </div>

                {activeDecision.protection_badges.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {activeDecision.protection_badges.map((badge) => (
                      <span
                        key={badge}
                        className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800"
                      >
                        <ShieldCheck className="h-3.5 w-3.5" weight="duotone" />
                        {badge}
                      </span>
                    ))}
                  </div>
                )}

                <p className="mt-3 text-sm font-medium text-zinc-900">
                  {activeDecision.recommended_action}
                </p>

                {/* Explainable Score Breakdown */}
                <div className="mt-4 rounded-lg border border-zinc-200/80 bg-zinc-50 p-3.5">
                  <div className="mb-2 text-xs font-semibold text-zinc-800">
                    Explainable score breakdown
                  </div>
                  <div className="space-y-2">
                    {activeDecision.score_breakdown.length > 0 ? (
                      activeDecision.score_breakdown.map((comp) => (
                        <div
                          key={comp.signal + comp.reason}
                          className="flex items-start justify-between gap-3 text-xs"
                        >
                          <div className="text-zinc-600">
                            <span className="font-mono font-semibold text-zinc-900">
                              {comp.signal}
                            </span>{" "}
                            <span>{comp.reason}</span>
                          </div>
                          <span
                            className={`shrink-0 font-mono font-semibold tabular-nums ${
                              comp.points > 0 ? "text-rose-700" : "text-emerald-700"
                            }`}
                          >
                            {comp.points > 0 ? `+${comp.points}` : comp.points}
                          </span>
                        </div>
                      ))
                    ) : (
                      <div className="text-xs text-zinc-500">
                        Zero adverse signals detected; clean baseline history.
                      </div>
                    )}
                  </div>
                </div>

                {/* Grounded Hindsight Reflect Output */}
                <div className="mt-4 rounded-lg border border-zinc-200 bg-zinc-50/90 p-3.5">
                  <div className="mb-2 flex items-center justify-between text-xs font-semibold text-zinc-700">
                    <span>
                      {switchingMode
                        ? "Updating Hindsight reflection..."
                        : `Hindsight reflect() · ${disposition}`}
                    </span>
                    <span className="font-mono text-xs text-emerald-700">
                      {activeDecision.mode_badge}
                    </span>
                  </div>
                  {switchingMode ? (
                    <div className="space-y-2 py-1">
                      <div className="h-3 w-5/6 animate-pulse rounded bg-zinc-200" />
                      <div className="h-3 w-4/6 animate-pulse rounded bg-zinc-200" />
                    </div>
                  ) : (
                    <div className="space-y-1.5 text-xs leading-relaxed text-zinc-700">
                      {narrativeLines.slice(0, 6).map((line, i) => (
                        <p key={`${i}-${line.slice(0, 12)}`}>{line}</p>
                      ))}
                    </div>
                  )}
                </div>

                {/* Evidence Pills */}
                {activeDecision.evidence_pills.length > 0 && (
                  <div className="mt-4 flex flex-wrap gap-1.5">
                    {activeDecision.evidence_pills.slice(0, 5).map((pill, idx) => (
                      <span
                        key={`${pill.label}-${idx}`}
                        title={pill.detail}
                        className="inline-flex items-center gap-1 rounded-md border border-zinc-200 bg-white px-2 py-1 text-xs text-zinc-700"
                      >
                        <Scales className="h-3 w-3 text-zinc-500" weight="regular" />
                        {pill.label}
                        {pill.proof_count ? ` ×${pill.proof_count}` : ""}
                      </span>
                    ))}
                  </div>
                )}
              </article>
            </div>

            {/* Closed-Loop Ground Truth Feedback */}
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-zinc-200 bg-white p-4">
              <div>
                <h3 className="text-sm font-semibold text-zinc-900">
                  Closed loop outcome feedback
                </h3>
                <p className="text-xs text-zinc-500">
                  Record warehouse verification to retain into Hindsight and refresh Watchlist.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    [
                      "CONFIRMED_FRAUD",
                      "Confirm fraud",
                      "bg-rose-600 hover:bg-rose-700 text-white",
                    ],
                    [
                      "GENUINE_DEFECT",
                      "Genuine defect",
                      "bg-emerald-700 hover:bg-emerald-800 text-white",
                    ],
                    [
                      "COURIER_TAMPERED",
                      "Courier tampered",
                      "bg-amber-600 hover:bg-amber-700 text-white",
                    ],
                    [
                      "GENUINE_RETURN",
                      "Genuine return",
                      "bg-zinc-900 hover:bg-zinc-800 text-white",
                    ],
                  ] as const
                ).map(([outcome, label, cls]) => (
                  <button
                    key={outcome}
                    type="button"
                    disabled={outcomeSaving !== null}
                    onClick={() => handleMarkOutcome(outcome)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition duration-200 active:scale-[0.98] disabled:opacity-50 ${cls}`}
                  >
                    <CheckCircle className="h-3.5 w-3.5" weight="regular" />
                    {outcomeSaving === outcome ? "Saving..." : label}
                  </button>
                ))}
              </div>
            </div>
          </>
        ) : (
          <div className="rounded-xl border border-dashed border-zinc-300 bg-white p-12 text-center text-sm text-zinc-500">
            Select any claim from the queue to inspect the split decision.
          </div>
        )}
      </section>

      {/* Live Browser Test Modal */}
      {scamModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 p-4 backdrop-blur-[2px]">
          <div className="w-full max-w-lg rounded-xl border border-zinc-200 bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-zinc-200 px-5 py-4">
              <div className="flex items-center gap-2.5">
                <Fingerprint className="h-5 w-5 text-emerald-700" weight="duotone" />
                <div>
                  <h3 className="text-sm font-semibold text-zinc-900">
                    Live browser return test
                  </h3>
                  <p className="text-xs text-zinc-500">
                    Probabilistic browser signal via FingerprintJS v5 (never device IMEI)
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setScamModalOpen(false)}
                className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSubmitLiveTest} className="space-y-3.5 p-5 text-xs">
              <div className="rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-2.5 text-xs text-zinc-600">
                Visitor signal:{" "}
                <code className="font-mono font-semibold text-zinc-900">
                  {fpId || "loading..."}
                </code>{" "}
                ({fpSource}) — salted HMAC-SHA256 hashed on server.
              </div>

              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="font-medium text-zinc-700">Alias email</span>
                  <input
                    type="text"
                    required
                    value={liveForm.customer_email}
                    onChange={(e) =>
                      setLiveForm({ ...liveForm, customer_email: e.target.value })
                    }
                    className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none"
                  />
                </label>
                <label className="block">
                  <span className="font-medium text-zinc-700">Phone</span>
                  <input
                    type="text"
                    value={liveForm.phone}
                    onChange={(e) => setLiveForm({ ...liveForm, phone: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none"
                  />
                </label>
              </div>

              <label className="block">
                <span className="font-medium text-zinc-700">Shipping address</span>
                <input
                  type="text"
                  required
                  value={liveForm.shipping_address}
                  onChange={(e) =>
                    setLiveForm({ ...liveForm, shipping_address: e.target.value })
                  }
                  className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none"
                />
              </label>

              <div className="grid grid-cols-3 gap-3">
                <label className="block">
                  <span className="font-medium text-zinc-700">SKU</span>
                  <input
                    type="text"
                    value={liveForm.sku}
                    onChange={(e) => setLiveForm({ ...liveForm, sku: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none"
                  />
                </label>
                <label className="block">
                  <span className="font-medium text-zinc-700">Dispatch (g)</span>
                  <input
                    type="number"
                    value={liveForm.dispatch_weight_g}
                    onChange={(e) =>
                      setLiveForm({
                        ...liveForm,
                        dispatch_weight_g: Number(e.target.value),
                      })
                    }
                    className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm tabular-nums focus:border-emerald-600 focus:outline-none"
                  />
                </label>
                <label className="block">
                  <span className="font-medium text-zinc-700">Return (g)</span>
                  <input
                    type="number"
                    value={liveForm.return_weight_g}
                    onChange={(e) =>
                      setLiveForm({
                        ...liveForm,
                        return_weight_g: Number(e.target.value),
                      })
                    }
                    className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm tabular-nums focus:border-emerald-600 focus:outline-none"
                  />
                </label>
              </div>

              <label className="block">
                <span className="font-medium text-zinc-700">Claim statement</span>
                <textarea
                  rows={2}
                  value={liveForm.review_text}
                  onChange={(e) =>
                    setLiveForm({ ...liveForm, review_text: e.target.value })
                  }
                  className="mt-1 w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none"
                />
              </label>

              <label className="flex cursor-pointer items-center justify-between rounded-lg border border-dashed border-zinc-300 px-3 py-2.5 text-zinc-600 hover:bg-zinc-50">
                <span className="inline-flex items-center gap-2">
                  <UploadSimple className="h-4 w-4" />
                  {liveForm.image_base64
                    ? "Photo attached (server computes ImageHash pHash)"
                    : "Optional: Upload damage photo for pHash check"}
                </span>
                <input
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => handleImageUpload(e.target.files?.[0])}
                />
              </label>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setScamModalOpen(false)}
                  className="rounded-lg border border-zinc-300 px-3.5 py-2 text-xs font-medium text-zinc-700 hover:bg-zinc-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingLive}
                  className="rounded-lg bg-zinc-900 px-4 py-2 text-xs font-semibold text-white hover:bg-zinc-800 disabled:opacity-50"
                >
                  {submittingLive ? "Evaluating with Hindsight..." : "Evaluate live claim"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
