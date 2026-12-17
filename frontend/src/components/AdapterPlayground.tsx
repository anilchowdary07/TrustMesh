import { useState } from "react";
import { ArrowRight, Check, Copy, Play, Wand2 } from "lucide-react";
import { api } from "../api/client";

type Platform = "shopify" | "woocommerce" | "shiprocket" | "custom";

const SAMPLES: Record<Platform, Record<string, unknown>> = {
  shopify: {
    order_id: "SHP-90412",
    email: "riya.sharma@example.in",
    currency: "INR",
    total_refund_amount: "3499.00",
    dispatch_weight_g: 320,
    return_weight_g: 46,
    reason_code: "ITEM_MISSING",
    note: "Package looked intact externally, earbuds missing inside.",
    shipping_address: {
      address1: "42 MG Road",
      city: "Gurugram",
      province: "HR",
      zip: "122001",
      phone: "+91-9811100021",
    },
    return_line_items: [
      {
        return_reason: "ITEM_MISSING",
        line_item: { sku: "SKU-910-EARBUDS", price: "3499.00", grams: 320 },
      },
    ],
  },
  woocommerce: {
    id: 77421,
    order_id: "WC-77421",
    amount: "2499.00",
    currency: "INR",
    reason: "Sole separated during morning jog, unworn outdoors.",
    billing: {
      email: "kabir.sen@example.in",
      phone: "+91-9830011223",
      address_1: "19 Park Street",
      city: "Kolkata",
      postcode: "700016",
    },
    line_items: [{ sku: "SKU-215-SNEAKERS", total: "2499.00", weight: "950" }],
    meta_data: [
      { key: "_dispatch_weight_g", value: "950" },
      { key: "_return_weight_g", value: "940" },
      { key: "_hub_code", value: "CCU-HUB-01" },
    ],
  },
  shiprocket: {
    awb: "AWB88901234",
    order_id: "ORD-IN-1003",
    sku: "SKU-910-EARBUDS",
    order_value: 3499,
    forward_weight_kg: 0.32,
    reverse_weight_kg: 0.048,
    current_status: "PICKUP_QC_FAILED",
    qc_fail_reason: "Reverse parcel weight 48g vs forward 320g; empty inner box.",
    courier_name: "EcomExpress",
    hub_code: "DEL-HUB-01",
    customer_email: "vikram.sharma91@example.in",
    customer_phone: "+91-9811100021",
    pickup_address: "42 MG Road, Sector 5, Gurugram",
  },
  custom: {
    webhook_event_id: "evt_custom_9981",
    order_number: "CUST-5510",
    buyer_email: "ananya.verma@example.in",
    buyer_phone: "+91-9820055100",
    delivery_addr: "Flat 7B, Koramangala 4th Block, Bengaluru",
    items: [{ item_sku: "SKU-402-AIRFRYER", price_inr: 5999, weight_grams: 4200 }],
    received_weight_g: 4195,
    return_reason: "DEFECTIVE",
    comment: "Thermal cutoff trips after 2 minutes.",
  },
};

export function AdapterPlayground() {
  const [platform, setPlatform] = useState<Platform>("shopify");
  const [rawJson, setRawJson] = useState<string>(
    JSON.stringify(SAMPLES.shopify, null, 2)
  );
  const [previewOut, setPreviewOut] = useState<Record<string, unknown> | null>(null);
  const [curlSnippet, setCurlSnippet] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);

  const switchPlatform = (p: Platform) => {
    setPlatform(p);
    setRawJson(JSON.stringify(SAMPLES[p], null, 2));
    setPreviewOut(null);
    setError(null);
  };

  const runPreview = async () => {
    setLoading(true);
    setError(null);
    try {
      const parsed = JSON.parse(rawJson) as Record<string, unknown>;
      const res = await api.previewAdapter(platform, "demo-store-in", parsed);
      setPreviewOut(res.canonical_event as unknown as Record<string, unknown>);
      setCurlSnippet(res.curl_snippet);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to preview adapter");
    } finally {
      setLoading(false);
    }
  };

  const runAutoMap = async () => {
    setLoading(true);
    setError(null);
    try {
      const parsed = JSON.parse(rawJson) as Record<string, unknown>;
      const res = await api.autoMapSchema("demo-store-in", parsed);
      setPreviewOut({
        provider: res.provider,
        saved_dot_path_spec: res.mapping_spec,
        canonical_event: res.preview_event,
      });
      setCurlSnippet(
        `curl -X POST http://localhost:8000/v1/events/return \\\n  -H "X-ReturnShield-Key: <KEY>" \\\n  -H "Content-Type: application/json" \\\n  -d '<any webhook matching saved dot-paths>'`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Auto-map failed");
    } finally {
      setLoading(false);
    }
  };

  const copyCurl = () => {
    if (!curlSnippet) return;
    navigator.clipboard?.writeText(curlSnippet);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              ["shopify", "Shopify Webhook"],
              ["woocommerce", "WooCommerce Webhook"],
              ["shiprocket", "Logistics QC (/logistics/tracking)"],
              ["custom", "Custom JSON + Auto-Mapper"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => switchPlatform(key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                platform === key
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          {platform === "custom" ? (
            <button
              type="button"
              disabled={loading}
              onClick={runAutoMap}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <Wand2 className="h-3.5 w-3.5" />
              {loading ? "Mapping..." : "Generate Mapping"}
            </button>
          ) : (
            <button
              type="button"
              disabled={loading}
              onClick={runPreview}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {loading ? "Transforming..." : "Transform to ReturnEventV1"}
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
          {error}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-800">
              Raw Store Webhook JSON (Contains Raw PII)
            </span>
            <span className="text-[11px] text-slate-500">Editable payload</span>
          </div>
          <textarea
            rows={18}
            value={rawJson}
            onChange={(e) => setRawJson(e.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-800 focus:border-slate-400 focus:outline-none"
          />
        </div>

        <div className="flex flex-col rounded-xl border border-slate-200 bg-slate-900 p-4 text-slate-100">
          <div className="mb-2 flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-400">
              <ArrowRight className="h-3.5 w-3.5" />
              Canonical ReturnEventV1 (PII Masked to hmac_... Hashes)
            </span>
            {curlSnippet && (
              <button
                type="button"
                onClick={copyCurl}
                className="inline-flex items-center gap-1 rounded bg-slate-800 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700"
              >
                {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                {copied ? "Copied cURL" : "Copy cURL"}
              </button>
            )}
          </div>
          <pre className="max-h-[380px] flex-1 overflow-auto rounded-lg bg-slate-950/60 p-3 font-mono text-xs leading-relaxed text-slate-200">
            {previewOut
              ? JSON.stringify(previewOut, null, 2)
              : "// Click Transform or Generate Mapping to inspect DPDP-safe canonical output."}
          </pre>
          {curlSnippet && (
            <pre className="mt-3 overflow-x-auto rounded-lg border border-slate-800 bg-slate-950 p-2.5 font-mono text-[11px] text-slate-300">
              {curlSnippet}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
