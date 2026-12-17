import { useEffect, useState } from "react";
import { Check, Code, Copy, SlidersHorizontal } from "@phosphor-icons/react";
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
      <div className="rounded-xl border border-zinc-200 bg-white p-5 lg:col-span-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-zinc-700" weight="duotone" />
            <h2 className="text-sm font-semibold text-zinc-900">
              Store revenue &amp; return inputs
            </h2>
          </div>
          <div className="inline-flex rounded-lg border border-zinc-200 bg-zinc-100/80 p-0.5 text-xs">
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
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  inputs.currency === c
                    ? "bg-white text-zinc-900 shadow-xs"
                    : "text-zinc-500"
                }`}
              >
                {c === "INR" ? "INR ₹" : "USD $"}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 space-y-4 text-xs">
          <label className="block">
            <div className="flex justify-between font-medium text-zinc-700">
              <span>Monthly orders</span>
              <span className="font-mono font-semibold tabular-nums">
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
              className="mt-1.5 w-full accent-emerald-700"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-zinc-700">
              <span>Average order value (AOV)</span>
              <span className="font-mono font-semibold tabular-nums">{fmt(inputs.aov)}</span>
            </div>
            <input
              type="range"
              min={inputs.currency === "INR" ? 400 : 15}
              max={inputs.currency === "INR" ? 12000 : 350}
              step={inputs.currency === "INR" ? 50 : 5}
              value={inputs.aov}
              onChange={(e) => setInputs({ ...inputs, aov: Number(e.target.value) })}
              className="mt-1.5 w-full accent-emerald-700"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-zinc-700">
              <span>Return rate (%)</span>
              <span className="font-mono font-semibold tabular-nums">{inputs.return_rate_pct}%</span>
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
              className="mt-1.5 w-full accent-emerald-700"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-zinc-700">
              <span>Abuse share of returns (%)</span>
              <span className="font-mono font-semibold tabular-nums">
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
              className="mt-1.5 w-full accent-emerald-700"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-zinc-700">
              <span>Gross margin (%)</span>
              <span className="font-mono font-semibold tabular-nums">{inputs.gross_margin_pct}%</span>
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
              className="mt-1.5 w-full accent-emerald-700"
            />
          </label>

          <label className="block">
            <div className="flex justify-between font-medium text-zinc-700">
              <span>Conservative capture rate (%)</span>
              <span className="font-mono font-semibold tabular-nums">{inputs.capture_rate_pct}%</span>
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
              className="mt-1.5 w-full accent-emerald-700"
            />
          </label>
        </div>
      </div>

      <div className="space-y-5 lg:col-span-7">
        <div className="rounded-xl border border-zinc-200 bg-white p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <span className="text-xs font-medium text-zinc-500">
                Projected net annual P&amp;L impact (formula estimate)
              </span>
              <div className="mt-1 text-3xl font-bold tracking-tight text-emerald-700 tabular-nums">
                {result ? fmt(result.net_annual_roi_impact) : "—"}
                <span className="ml-1.5 text-sm font-normal text-zinc-500">/ year</span>
              </div>
            </div>
            <div className="text-right text-xs text-zinc-500">
              <div>
                Annual orders:{" "}
                <strong className="font-mono text-zinc-800 tabular-nums">
                  {result?.annual_orders.toLocaleString() ?? "—"}
                </strong>
              </div>
              <div>
                Annual returns:{" "}
                <strong className="font-mono text-zinc-800 tabular-nums">
                  {result?.annual_returns.toLocaleString() ?? "—"}
                </strong>
              </div>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 divide-y divide-zinc-200 rounded-lg border border-zinc-200 bg-zinc-50/70 sm:grid-cols-3 sm:divide-x sm:divide-y-0">
            <div className="p-3.5">
              <div className="text-xs font-medium text-emerald-800">
                Fraud leakage prevented
              </div>
              <div className="mt-1 text-lg font-semibold text-zinc-900 tabular-nums">
                {result ? fmt(result.projected_fraud_prevented) : "—"}
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-xs font-medium text-sky-800">
                Honest buyer LTV saved
              </div>
              <div className="mt-1 text-lg font-semibold text-zinc-900 tabular-nums">
                {result ? fmt(result.honest_customer_revenue_saved) : "—"}
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-xs font-medium text-zinc-600">
                Ops hours saved / year
              </div>
              <div className="mt-1 text-lg font-semibold text-zinc-900 tabular-nums">
                {result ? `${result.manual_ops_hours_saved.toLocaleString()} hrs` : "—"}
              </div>
            </div>
          </div>

          <div className="mt-4 rounded-lg border border-zinc-200/80 bg-zinc-50 p-4">
            <div className="mb-2 text-xs font-semibold text-zinc-800">
              Transparent formula breakdown
            </div>
            <div className="space-y-2 text-xs">
              {result?.formula_breakdown.map((line) => (
                <div
                  key={line.metric}
                  className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200/70 pb-1.5 last:border-none last:pb-0"
                >
                  <div>
                    <span className="font-medium text-zinc-800">{line.metric}: </span>
                    <span className="text-zinc-500">{line.formula}</span>
                  </div>
                  <span className="font-mono font-semibold text-zinc-900 tabular-nums">
                    {line.value_formatted}
                  </span>
                </div>
              ))}
            </div>
            <p className="mt-2.5 text-xs text-zinc-500">{result?.assumptions_note}</p>
          </div>
        </div>

        <div className="rounded-xl border border-zinc-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Code className="h-4 w-4 text-emerald-700" weight="duotone" />
              <h3 className="text-sm font-semibold text-zinc-900">
                Connect your store in 5 minutes
              </h3>
            </div>
            <button
              type="button"
              onClick={copySnippet}
              className="inline-flex items-center gap-1 rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-100"
            >
              {copied ? (
                <Check className="h-3.5 w-3.5 text-emerald-700" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <pre className="mt-3 overflow-x-auto rounded-lg border border-zinc-200 bg-zinc-50 p-3.5 font-mono text-xs leading-relaxed text-zinc-800">
            <code>{quickSnippet}</code>
          </pre>
        </div>
      </div>
    </div>
  );
}
