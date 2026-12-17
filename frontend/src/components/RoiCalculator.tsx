import { useEffect, useState } from "react";
import { Calculator, Code2, Copy, Check } from "lucide-react";
import { api, type RoiEstimatePayload, type RoiEstimateResponse } from "../api/client";

export function RoiCalculator() {
  const [inputs, setInputs] = useState<RoiEstimatePayload>({
    monthly_orders: 12000,
    aov: 1850,
    currency: "INR",
    return_rate_pct: 14,
    estimated_abuse_share_of_returns_pct: 12,
    gross_margin_pct: 38,
    capture_rate_pct: 55,
    false_positive_churn_cost_multiplier: 2.2,
    ops_cost_per_manual_review: 45,
  });
  const [result, setResult] = useState<RoiEstimateResponse | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let active = true;
    api
      .estimateRoi(inputs)
      .then((res) => {
        if (active) setResult(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [inputs]);

  const sym = inputs.currency === "INR" ? "₹" : "$";
  const fmt = (n: number) => `${sym}${Math.round(n).toLocaleString("en-IN")}`;

  const quickSnippet = `// 5-Minute Shopify / WooCommerce / Custom Webhook Integration
POST https://your-returnshield-host/webhooks/shopify/my-merchant-id
Headers:
  Content-Type: application/json
  X-Shopify-Hmac-Sha256: <raw_body_base64_hmac>
  X-Shopify-Topic: returns/request

// ReturnShield responds <50ms with 200 OK, hashes PII with per-merchant
// HMAC-SHA256, runs deterministic + Hindsight memory checks, and delivers
// a signed 0-100 decision callback (X-ReturnShield-Signature).`;

  const copySnippet = () => {
    navigator.clipboard?.writeText(quickSnippet);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <div className="rounded-xl border border-slate-200 bg-white p-5 lg:col-span-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Calculator className="h-4 w-4 text-slate-700" />
            <h2 className="text-sm font-semibold text-slate-900">
              Store Revenue &amp; Return Parameters
            </h2>
          </div>
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            {(["INR", "USD"] as const).map((c) => (
              <button
                key={c}
                type="button"
                onClick={() =>
                  setInputs((prev) => ({
                    ...prev,
                    currency: c,
                    aov: c === "INR" ? 1850 : 65,
                    ops_cost_per_manual_review: c === "INR" ? 45 : 3,
                  }))
                }
                className={`rounded-md px-2.5 py-1 font-medium ${
                  inputs.currency === c
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-500"
                }`}
              >
                {c === "INR" ? "INR ₹" : "USD $"}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 space-y-4 text-xs">
          <label className="block">
            <div className="flex justify-between font-medium text-slate-700">
              <span>Monthly Orders</span>
              <span className="tabular-nums font-semibold">
                {inputs.monthly_orders.toLocaleString()}
              </span>
            </div>
            <input
              type="range"
              min={500}
              max={100000}
              step={500}
              value={inputs.monthly_orders}
              onChange={(e) =>
                setInputs({ ...inputs, monthly_orders: Number(e.target.value) })
              }
              className="mt-1.5 w-full accent-slate-900"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-slate-700">
              <span>Average Order Value (AOV)</span>
              <span className="tabular-nums font-semibold">{fmt(inputs.aov)}</span>
            </div>
            <input
              type="range"
              min={inputs.currency === "INR" ? 400 : 15}
              max={inputs.currency === "INR" ? 12000 : 350}
              step={inputs.currency === "INR" ? 50 : 5}
              value={inputs.aov}
              onChange={(e) => setInputs({ ...inputs, aov: Number(e.target.value) })}
              className="mt-1.5 w-full accent-slate-900"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-slate-700">
              <span>Return Rate (%)</span>
              <span className="tabular-nums font-semibold">{inputs.return_rate_pct}%</span>
            </div>
            <input
              type="range"
              min={2}
              max={40}
              step={0.5}
              value={inputs.return_rate_pct}
              onChange={(e) =>
                setInputs({ ...inputs, return_rate_pct: Number(e.target.value) })
              }
              className="mt-1.5 w-full accent-slate-900"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-slate-700">
              <span>Estimated Abuse Share of Returns (%)</span>
              <span className="tabular-nums font-semibold">
                {inputs.estimated_abuse_share_of_returns_pct}%
              </span>
            </div>
            <input
              type="range"
              min={2}
              max={35}
              step={0.5}
              value={inputs.estimated_abuse_share_of_returns_pct}
              onChange={(e) =>
                setInputs({
                  ...inputs,
                  estimated_abuse_share_of_returns_pct: Number(e.target.value),
                })
              }
              className="mt-1.5 w-full accent-slate-900"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-slate-700">
              <span>Gross Margin (%)</span>
              <span className="tabular-nums font-semibold">{inputs.gross_margin_pct}%</span>
            </div>
            <input
              type="range"
              min={15}
              max={80}
              step={1}
              value={inputs.gross_margin_pct}
              onChange={(e) =>
                setInputs({ ...inputs, gross_margin_pct: Number(e.target.value) })
              }
              className="mt-1.5 w-full accent-slate-900"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-slate-700">
              <span>Conservative Abuse Capture Rate (%)</span>
              <span className="tabular-nums font-semibold">{inputs.capture_rate_pct}%</span>
            </div>
            <input
              type="range"
              min={25}
              max={85}
              step={5}
              value={inputs.capture_rate_pct}
              onChange={(e) =>
                setInputs({ ...inputs, capture_rate_pct: Number(e.target.value) })
              }
              className="mt-1.5 w-full accent-slate-900"
            />
          </label>
        </div>
      </div>

      <div className="space-y-5 lg:col-span-7">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Projected Net Annual P&amp;L Impact (Formula Estimate)
              </span>
              <div className="mt-1 text-3xl font-bold tracking-tight text-emerald-700 tabular-nums">
                {result ? fmt(result.net_annual_roi_impact) : "—"}
                <span className="ml-1.5 text-sm font-normal text-slate-500">/ year</span>
              </div>
            </div>
            <div className="text-right text-xs text-slate-500">
              <div>
                Annual Orders:{" "}
                <strong className="text-slate-800 tabular-nums">
                  {result?.annual_orders.toLocaleString() ?? "—"}
                </strong>
              </div>
              <div>
                Annual Returns:{" "}
                <strong className="text-slate-800 tabular-nums">
                  {result?.annual_returns.toLocaleString() ?? "—"}
                </strong>
              </div>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-lg bg-emerald-50/80 p-3 ring-1 ring-emerald-200/70">
              <div className="text-[11px] font-medium text-emerald-800">
                Fraud Leakage Prevented
              </div>
              <div className="mt-1 text-lg font-semibold text-emerald-900 tabular-nums">
                {result ? fmt(result.projected_fraud_prevented) : "—"}
              </div>
            </div>
            <div className="rounded-lg bg-sky-50/80 p-3 ring-1 ring-sky-200/70">
              <div className="text-[11px] font-medium text-sky-800">
                Honest Customer LTV Saved
              </div>
              <div className="mt-1 text-lg font-semibold text-sky-900 tabular-nums">
                {result ? fmt(result.honest_customer_revenue_saved) : "—"}
              </div>
            </div>
            <div className="rounded-lg bg-slate-100 p-3 ring-1 ring-slate-200">
              <div className="text-[11px] font-medium text-slate-700">
                Ops Hours Saved / Year
              </div>
              <div className="mt-1 text-lg font-semibold text-slate-900 tabular-nums">
                {result ? `${result.manual_ops_hours_saved.toLocaleString()} hrs` : "—"}
              </div>
            </div>
          </div>

          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3.5">
            <div className="mb-2 text-xs font-semibold text-slate-800">
              Transparent Formula Breakdown
            </div>
            <div className="space-y-1.5 text-xs">
              {result?.formula_breakdown.map((line) => (
                <div
                  key={line.metric}
                  className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/70 pb-1 last:border-none last:pb-0"
                >
                  <div>
                    <span className="font-medium text-slate-800">{line.metric}: </span>
                    <span className="text-slate-500">{line.formula}</span>
                  </div>
                  <span className="font-semibold text-slate-900 tabular-nums">
                    {line.value_formatted}
                  </span>
                </div>
              ))}
            </div>
            <p className="mt-2.5 text-[11px] text-slate-500">{result?.assumptions_note}</p>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-900 p-5 text-slate-100">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Code2 className="h-4 w-4 text-emerald-400" />
              <h3 className="text-sm font-semibold">Connect Your Store in 5 Minutes</h3>
            </div>
            <button
              type="button"
              onClick={copySnippet}
              className="inline-flex items-center gap-1 rounded-md bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <pre className="mt-3 overflow-x-auto text-xs leading-relaxed text-slate-300">
            <code>{quickSnippet}</code>
          </pre>
        </div>
      </div>
    </div>
  );
}
