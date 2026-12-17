export type ActionBand =
  | "TRUSTED_FAST_TRACK"
  | "SOFT_VERIFY"
  | "QC_HOLD"
  | "MANUAL_REVIEW";

export type DispositionMode = "investigator" | "support";
export type OutcomeLabel =
  | "CONFIRMED_FRAUD"
  | "GENUINE_DEFECT"
  | "COURIER_TAMPERED"
  | "GENUINE_RETURN";

export type ModeBadge =
  | "LIVE_HINDSIGHT"
  | "GROQ_ONLY_DEGRADED"
  | "OFFLINE_FIXTURE_MODE";

export interface ReturnEventV1 {
  schema_version: "1.0";
  event_id: string;
  event_type: "return_requested" | "qc_completed" | "refund_disputed";
  source_platform: "shopify" | "woocommerce" | "shiprocket" | "custom";
  merchant_id: string;
  occurred_at: string;
  order: {
    order_id: string;
    sku: string;
    product_category: string;
    value: number;
    currency: string;
    dispatch_weight_g: number;
    expected_serial_hash?: string | null;
  };
  identity_hashes: {
    customer_hash: string;
    addr_hash: string;
    payment_hash: string;
    phone_hash: string;
    device_hash: string;
    device_source: string;
    integrity_passed?: boolean | null;
  };
  claim: {
    reason_code: string;
    review_text: string;
    image_phash?: string | null;
    return_weight_g?: number | null;
    returned_serial_hash?: string | null;
    days_since_delivery: number;
  };
  logistics: {
    courier_partner?: string | null;
    hub_code?: string | null;
    qc_status?: string | null;
  };
  data_origin: "real_webhook" | "synthetic_demo" | "ieee_cis_replay" | "uci_retail_replay";
}

export interface ScoreComponent {
  signal: string;
  points: number;
  reason: string;
  source: "deterministic" | "hindsight_memory" | "customer_protection";
}

export interface EvidencePill {
  label: string;
  category: "memory_link" | "policy_kb" | "deterministic" | "protection";
  detail: string;
  proof_count?: number | null;
}

export interface DecisionResult {
  event_id: string;
  merchant_id: string;
  order_id: string;
  score: number;
  band: ActionBand;
  recommended_action: string;
  score_breakdown: ScoreComponent[];
  protection_badges: string[];
  evidence_pills: EvidencePill[];
  policy_citations: string[];
  disposition_mode: DispositionMode;
  hindsight_narrative: string;
  customer_message_draft?: string | null;
  stateless_ai_comparison: {
    decision: string;
    reason: string;
    blind_spots: string[];
    provider: string;
  };
  mode_badge: ModeBadge;
  recalled_memory_count: number;
  latency_ms: number;
  evaluated_at: string;
}

export interface ClaimQueueItem {
  event: ReturnEventV1;
  decision: DecisionResult | null;
  verified_outcome: {
    event_id: string;
    outcome: OutcomeLabel;
    notes: string;
    retained_to_hindsight: number;
    created_at: string;
  } | null;
}

export interface LiveKpisResponse {
  merchant_id: string;
  total_events: number;
  total_decisions: number;
  loss_prevented_value: number;
  honest_fast_tracked: number;
  patterns_learned: number;
  active_debias_skus: number;
  debias_sku_list: string[];
  band_counts: Record<string, number>;
  mode_badge: ModeBadge;
  groq_enabled: boolean;
  groq_model: string;
}

export interface MemoryInspectorResponse {
  mode: ModeBadge;
  bank_id: string;
  knowledge_bank_id: string;
  watchlist: {
    id: string;
    name: string;
    content: string;
    last_refreshed_at?: string;
    is_stale?: boolean;
  };
  observations: Array<{
    id: string;
    type?: string;
    text: string;
    proof_count?: number | null;
    tags: string[];
    occurred_start?: string;
    mentioned_at?: string;
  }>;
  cluster_graph: {
    merchant_id: string;
    nodes: Array<{
      id: string;
      label: string;
      kind: string;
      band?: string;
      outcome?: string | null;
      score?: number | null;
      sku?: string;
    }>;
    edges: Array<{
      source: string;
      target: string;
      relation: string;
      outcome?: string | null;
    }>;
  };
}

export interface RoiEstimatePayload {
  monthly_orders: number;
  aov: number;
  currency: "INR" | "USD";
  return_rate_pct: number;
  estimated_abuse_share_of_returns_pct: number;
  gross_margin_pct: number;
  capture_rate_pct: number;
  false_positive_churn_cost_multiplier: number;
  ops_cost_per_manual_review: number;
}

export interface RoiEstimateResponse {
  currency: "INR" | "USD";
  annual_orders: number;
  annual_returns: number;
  annual_abuse_exposure: number;
  projected_fraud_prevented: number;
  honest_customer_revenue_saved: number;
  manual_ops_cost_saved: number;
  manual_ops_hours_saved: number;
  net_annual_roi_impact: number;
  assumptions_note: string;
  formula_breakdown: Array<{
    metric: string;
    formula: string;
    value_formatted: string;
  }>;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return (await res.json()) as T;
}

export const api = {
  getLiveKpis: (merchantId = "demo-store-in") =>
    requestJson<LiveKpisResponse>(`/v1/roi/live-kpis?merchant_id=${encodeURIComponent(merchantId)}`),

  listClaims: (merchantId = "demo-store-in") =>
    requestJson<{ merchant_id: string; items: ClaimQueueItem[] }>(
      `/v1/claims?merchant_id=${encodeURIComponent(merchantId)}`
    ),

  evaluateClaim: (event: ReturnEventV1, dispositionMode: DispositionMode) =>
    requestJson<DecisionResult>("/v1/claims/evaluate", {
      method: "POST",
      body: JSON.stringify({ event, disposition_mode: dispositionMode, persist: true }),
    }),

  submitLiveTest: (payload: Record<string, unknown>) =>
    requestJson<DecisionResult>("/v1/claims/live-test", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  recordOutcome: (
    eventId: string,
    merchantId: string,
    outcome: OutcomeLabel,
    notes: string
  ) =>
    requestJson<{
      event_id: string;
      outcome: OutcomeLabel;
      retained_to_hindsight: boolean;
      watchlist_refreshed: boolean;
      message: string;
    }>("/v1/claims/outcome", {
      method: "POST",
      body: JSON.stringify({
        event_id: eventId,
        merchant_id: merchantId,
        outcome,
        notes,
        reviewer: "console_operator",
      }),
    }),

  previewAdapter: (
    platform: "shopify" | "woocommerce" | "shiprocket" | "custom",
    merchantId: string,
    payload: Record<string, unknown>,
    headers: Record<string, string> = {}
  ) =>
    requestJson<{
      platform: string;
      signature_verified: boolean | null;
      dedupe_key: string;
      canonical_event: ReturnEventV1;
      curl_snippet: string;
    }>("/v1/adapters/preview", {
      method: "POST",
      body: JSON.stringify({ platform, merchant_id: merchantId, payload, headers }),
    }),

  autoMapSchema: (merchantId: string, samplePayload: Record<string, unknown>) =>
    requestJson<{
      merchant_id: string;
      provider: string;
      mapping_spec: Record<string, string | null>;
      preview_event: ReturnEventV1;
    }>("/v1/adapters/auto-map", {
      method: "POST",
      body: JSON.stringify({
        merchant_id: merchantId,
        sample_payload: samplePayload,
        save_mapping: true,
      }),
    }),

  getMemoryInspector: (merchantId = "demo-store-in") =>
    requestJson<MemoryInspectorResponse>(
      `/v1/memory/inspector?merchant_id=${encodeURIComponent(merchantId)}`
    ),

  refreshWatchlist: (merchantId = "demo-store-in") =>
    requestJson<{
      mode: string;
      mental_model_id: string;
      content: string;
      refreshed: boolean;
    }>(`/v1/memory/watchlist/refresh?merchant_id=${encodeURIComponent(merchantId)}`, {
      method: "POST",
    }),

  getLatestBenchmark: () =>
    requestJson<{
      status: "ready" | "not_run";
      message?: string;
      commands?: string[];
      result?: Record<string, unknown>;
    }>("/v1/benchmarks/latest"),

  estimateRoi: (payload: RoiEstimatePayload) =>
    requestJson<RoiEstimateResponse>("/v1/roi/estimate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
