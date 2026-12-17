import { useState } from "react";
import {
  AlertOctagon,
  CheckCircle2,
  Fingerprint,
  FlaskConical,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Upload,
  UserCheck,
  X,
} from "lucide-react";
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

const BAND_STYLES: Record<ActionBand, string> = {
  TRUSTED_FAST_TRACK: "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200",
  SOFT_VERIFY: "bg-sky-50 text-sky-800 ring-1 ring-sky-200",
  QC_HOLD: "bg-amber-50 text-amber-800 ring-1 ring-amber-200",
  MANUAL_REVIEW: "bg-rose-50 text-rose-800 ring-1 ring-rose-200",
};

export function SplitDecisionView({
  items,
  selectedEventId,
  onSelectEvent,
  onReloadQueue,
}: Props) {
  const [disposition, setDisposition] = useState<DispositionMode>("investigator");
  const [overrideDecision, setOverrideDecision] = useState<DecisionResult | null>(null);
  const [switchingMode, setSwitchingMode] = useState(false);
  const [outcomeSaving, setOutcomeSaving] = useState<OutcomeLabel | null>(null);
  const [statusBanner, setStatusBanner] = useState<string | null>(null);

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

  const selected =
    items.find((i) => i.event.event_id === selectedEventId) ?? items[0] ?? null;
  const activeDecision =
    overrideDecision && overrideDecision.event_id === selected?.event.event_id
      ? overrideDecision
      : selected?.decision ?? null;

  const handleSelect = (eventId: string) => {
    setOverrideDecision(null);
    setStatusBanner(null);
    onSelectEvent(eventId);
  };

  const handleToggleDisposition = async (mode: DispositionMode) => {
    setDisposition(mode);
    if (!selected) return;
    setSwitchingMode(true);
    try {
      const updated = await api.evaluateClaim(selected.event, mode);
      setOverrideDecision(updated);
    } finally {
      setSwitchingMode(false);
    }
  };

  const handleMarkOutcome = async (outcome: OutcomeLabel) => {
    if (!selected) return;
    setOutcomeSaving(outcome);
    setStatusBanner(null);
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
        `Evaluated live browser claim ${dec.order_id} (Score ${dec.score}/100 · ${dec.band}).`
      );
      await onReloadQueue(dec.event_id);
    } finally {
      setSubmittingLive(false);
    }
  };

  return (
    <div className="grid gap-5 lg:grid-cols-12">
      {/* Left Rail: Chronological Demo & Live Queue */}
      <aside className="rounded-xl border border-slate-200 bg-white lg:col-span-4">
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Return Claims Queue</h2>
            <p className="text-[11px] text-slate-500">
              Chronological events ({items.length})
            </p>
          </div>
          <button
            type="button"
            onClick={openScamModal}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-white shadow-xs transition hover:bg-slate-800"
          >
            <FlaskConical className="h-3.5 w-3.5 text-emerald-400" />
            Try to Scam It
          </button>
        </div>

        <div className="max-h-[680px] divide-y divide-slate-100 overflow-y-auto">
          {items.map(({ event, decision, verified_outcome }) => {
            const isSelected = selected?.event.event_id === event.event_id;
            const band = decision?.band ?? "SOFT_VERIFY";
            return (
              <button
                key={event.event_id}
                type="button"
                onClick={() => handleSelect(event.event_id)}
                className={`w-full px-4 py-3 text-left transition ${
                  isSelected ? "bg-slate-100/90" : "hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-slate-900">
                    {event.order.order_id}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${BAND_STYLES[band]}`}
                  >
                    {band}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between text-xs text-slate-600">
                  <span>
                    {event.order.sku} · ₹{event.order.value.toLocaleString("en-IN")}
                  </span>
                  <span className="font-semibold tabular-nums text-slate-900">
                    {decision?.score ?? "—"}/100
                  </span>
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  <span className="rounded bg-slate-200/70 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
                    {event.data_origin === "synthetic_demo"
                      ? "SYNTHETIC DEMO"
                      : event.data_origin.toUpperCase()}
                  </span>
                  {verified_outcome && (
                    <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700">
                      {verified_outcome.outcome}
                    </span>
                  )}
                  {decision?.protection_badges.slice(0, 1).map((b) => (
                    <span
                      key={b}
                      className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700"
                    >
                      PROTECTED
                    </span>
                  ))}
                </div>
              </button>
            );
          })}
        </div>
      </aside>

      {/* Main Split-Screen Comparison */}
      <section className="space-y-4 lg:col-span-8">
        {statusBanner && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900">
            {statusBanner}
          </div>
        )}

        {selected && activeDecision ? (
          <>
            {/* Top Context + Disposition Switch */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-sm font-bold text-slate-900">
                    {selected.event.order.order_id}
                  </span>
                  <span className="text-xs text-slate-500">
                    {selected.event.order.sku} · {selected.event.claim.reason_code}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-600">
                    cust:{selected.event.identity_hashes.customer_hash.slice(0, 12)}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600">
                  “{selected.event.claim.review_text || "No claim text"}”
                </p>
              </div>

              <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
                <button
                  type="button"
                  disabled={switchingMode}
                  onClick={() => handleToggleDisposition("investigator")}
                  className={`inline-flex items-center gap-1 rounded-md px-3 py-1.5 font-medium transition ${
                    disposition === "investigator"
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Investigator Mode
                </button>
                <button
                  type="button"
                  disabled={switchingMode}
                  onClick={() => handleToggleDisposition("support")}
                  className={`inline-flex items-center gap-1 rounded-md px-3 py-1.5 font-medium transition ${
                    disposition === "support"
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <UserCheck className="h-3.5 w-3.5" />
                  Support Mode
                </button>
              </div>
            </div>

            {/* Side-by-Side Split: Stateless AI vs ReturnShield Hindsight */}
            <div className="grid gap-4 md:grid-cols-2">
              {/* Left: Stateless AI */}
              <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Stateless AI Baseline
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-600">
                    {activeDecision.stateless_ai_comparison.provider}
                  </span>
                </div>
                <div className="mt-3">
                  <span className="inline-flex items-center gap-1.5 rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-800">
                    <AlertOctagon className="h-3.5 w-3.5 text-slate-500" />
                    {activeDecision.stateless_ai_comparison.decision}
                  </span>
                  <p className="mt-2.5 text-xs leading-relaxed text-slate-600">
                    {activeDecision.stateless_ai_comparison.reason}
                  </p>
                </div>
                <div className="mt-4 rounded-lg bg-slate-50 p-3">
                  <div className="text-[11px] font-semibold text-slate-700">
                    Memory Blind Spots (Single-Event Only)
                  </div>
                  <ul className="mt-1.5 space-y-1 text-[11px] text-slate-500">
                    {activeDecision.stateless_ai_comparison.blind_spots.map((b) => (
                      <li key={b}>• {b}</li>
                    ))}
                  </ul>
                </div>
              </div>

              {/* Right: ReturnShield + Hindsight */}
              <div className="flex flex-col rounded-xl border-2 border-slate-900 bg-white p-4 shadow-xs">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-900">
                    ReturnShield + Hindsight
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${BAND_STYLES[activeDecision.band]}`}
                  >
                    {activeDecision.band}
                  </span>
                </div>

                <div className="mt-3 flex items-baseline justify-between">
                  <div>
                    <span className="text-3xl font-bold tracking-tight text-slate-900 tabular-nums">
                      {activeDecision.score}
                    </span>
                    <span className="text-xs text-slate-500"> / 100 risk score</span>
                  </div>
                  <span className="text-[11px] text-slate-500 tabular-nums">
                    {activeDecision.recalled_memory_count} recalled ·{" "}
                    {activeDecision.latency_ms}ms
                  </span>
                </div>

                {activeDecision.protection_badges.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {activeDecision.protection_badges.map((badge) => (
                      <span
                        key={badge}
                        className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-1 text-[11px] font-semibold text-emerald-800 ring-1 ring-emerald-200"
                      >
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {badge}
                      </span>
                    ))}
                  </div>
                )}

                <p className="mt-2.5 text-xs font-medium text-slate-800">
                  {activeDecision.recommended_action}
                </p>

                {/* Score Breakdown */}
                <div className="mt-3 space-y-1.5 rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-[11px] font-semibold text-slate-700">
                    Explainable Score Breakdown
                  </div>
                  {activeDecision.score_breakdown.length > 0 ? (
                    activeDecision.score_breakdown.map((comp) => (
                      <div
                        key={comp.signal + comp.reason}
                        className="flex items-start justify-between gap-2 text-[11px]"
                      >
                        <div className="text-slate-700">
                          <span className="font-mono font-semibold">{comp.signal}</span>
                          <span className="text-slate-500"> — {comp.reason}</span>
                        </div>
                        <span
                          className={`shrink-0 font-mono font-bold tabular-nums ${
                            comp.points > 0 ? "text-rose-700" : "text-emerald-700"
                          }`}
                        >
                          {comp.points > 0 ? `+${comp.points}` : comp.points}
                        </span>
                      </div>
                    ))
                  ) : (
                    <div className="text-[11px] text-slate-500">
                      0 risk signals triggered (clean baseline).
                    </div>
                  )}
                </div>

                {/* Hindsight Reflect Narrative */}
                <div className="mt-3 rounded-lg bg-slate-900 p-3 text-xs text-slate-100">
                  <div className="mb-1 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-emerald-400">
                    <span>Hindsight reflect() · {disposition}</span>
                    <span>{activeDecision.mode_badge}</span>
                  </div>
                  <p className="whitespace-pre-wrap leading-relaxed text-slate-200">
                    {activeDecision.hindsight_narrative}
                  </p>
                </div>

                {/* Evidence & Policy KB Pills */}
                {activeDecision.evidence_pills.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {activeDecision.evidence_pills.slice(0, 5).map((pill, idx) => (
                      <span
                        key={`${pill.label}-${idx}`}
                        title={pill.detail}
                        className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[10px] font-medium text-slate-700"
                      >
                        <Scale className="h-3 w-3 text-slate-500" />
                        {pill.label}
                        {pill.proof_count ? ` (×${pill.proof_count})` : ""}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Closed-Loop Verified Outcome Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3">
              <div>
                <div className="text-xs font-semibold text-slate-900">
                  Closed-Loop Ground Truth Feedback → Hindsight retain()
                </div>
                <div className="text-[11px] text-slate-500">
                  Recording an outcome retains a high-signal memory and refreshes the
                  Watchlist so future linked claims adapt immediately.
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    ["CONFIRMED_FRAUD", "bg-rose-600 hover:bg-rose-700 text-white"],
                    ["GENUINE_DEFECT", "bg-emerald-600 hover:bg-emerald-700 text-white"],
                    ["COURIER_TAMPERED", "bg-amber-600 hover:bg-amber-700 text-white"],
                    ["GENUINE_RETURN", "bg-slate-800 hover:bg-slate-900 text-white"],
                  ] as const
                ).map(([label, cls]) => (
                  <button
                    key={label}
                    type="button"
                    disabled={outcomeSaving !== null}
                    onClick={() => handleMarkOutcome(label)}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[11px] font-semibold transition disabled:opacity-50 ${cls}`}
                  >
                    <CheckCircle2 className="h-3 w-3" />
                    {outcomeSaving === label ? "Saving..." : label}
                  </button>
                ))}
              </div>
            </div>
          </>
        ) : (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
            Select a return claim from the queue to inspect the split decision.
          </div>
        )}
      </section>

      {/* "Try to Scam It" Live Fingerprint Modal */}
      {scamModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
              <div className="flex items-center gap-2">
                <Fingerprint className="h-5 w-5 text-emerald-600" />
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Live Browser Test (“Try to Scam It”)
                  </h3>
                  <p className="text-[11px] text-slate-500">
                    Uses @fingerprintjs/fingerprintjs v5 (probabilistic browser signal, never IMEI)
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setScamModalOpen(false)}
                className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSubmitLiveTest} className="space-y-3 p-5 text-xs">
              <div className="rounded-lg bg-slate-50 px-3 py-2 text-[11px] text-slate-600">
                Captured Browser Fingerprint:{" "}
                <code className="font-mono font-semibold text-slate-900">
                  {fpId || "loading..."}
                </code>{" "}
                ({fpSource}) — hashed server-side with HMAC-SHA256 before Hindsight.
              </div>

              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="font-medium text-slate-700">Alias Email</span>
                  <input
                    type="text"
                    value={liveForm.customer_email}
                    onChange={(e) =>
                      setLiveForm({ ...liveForm, customer_email: e.target.value })
                    }
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  />
                </label>
                <label className="block">
                  <span className="font-medium text-slate-700">Phone</span>
                  <input
                    type="text"
                    value={liveForm.phone}
                    onChange={(e) => setLiveForm({ ...liveForm, phone: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  />
                </label>
              </div>

              <label className="block">
                <span className="font-medium text-slate-700">Shipping Address</span>
                <input
                  type="text"
                  value={liveForm.shipping_address}
                  onChange={(e) =>
                    setLiveForm({ ...liveForm, shipping_address: e.target.value })
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              </label>

              <div className="grid grid-cols-3 gap-3">
                <label className="block">
                  <span className="font-medium text-slate-700">SKU</span>
                  <input
                    type="text"
                    value={liveForm.sku}
                    onChange={(e) => setLiveForm({ ...liveForm, sku: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  />
                </label>
                <label className="block">
                  <span className="font-medium text-slate-700">Dispatch (g)</span>
                  <input
                    type="number"
                    value={liveForm.dispatch_weight_g}
                    onChange={(e) =>
                      setLiveForm({
                        ...liveForm,
                        dispatch_weight_g: Number(e.target.value),
                      })
                    }
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  />
                </label>
                <label className="block">
                  <span className="font-medium text-slate-700">Return (g)</span>
                  <input
                    type="number"
                    value={liveForm.return_weight_g}
                    onChange={(e) =>
                      setLiveForm({
                        ...liveForm,
                        return_weight_g: Number(e.target.value),
                      })
                    }
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  />
                </label>
              </div>

              <label className="block">
                <span className="font-medium text-slate-700">Claim Narrative</span>
                <textarea
                  rows={2}
                  value={liveForm.review_text}
                  onChange={(e) =>
                    setLiveForm({ ...liveForm, review_text: e.target.value })
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              </label>

              <label className="flex cursor-pointer items-center justify-between rounded-lg border border-dashed border-slate-300 px-3 py-2 text-slate-600 hover:bg-slate-50">
                <span className="inline-flex items-center gap-1.5">
                  <Upload className="h-3.5 w-3.5" />
                  {liveForm.image_base64
                    ? "Damage photo attached (server will compute pHash)"
                    : "Optional: Upload damage photo (runs real ImageHash pHash)"}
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
                  className="rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingLive}
                  className="rounded-lg bg-slate-900 px-4 py-1.5 font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {submittingLive ? "Evaluating..." : "Submit Live Return Claim"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
