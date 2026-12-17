"""Canonical ReturnShield event, decision, and outcome schemas."""

from typing import Any, Literal

from pydantic import BaseModel, Field

EventType = Literal["return_requested", "qc_completed", "refund_disputed"]
SourcePlatform = Literal["shopify", "woocommerce", "shiprocket", "custom"]
DataOrigin = Literal["real_webhook", "synthetic_demo", "ieee_cis_replay", "uci_retail_replay"]
DeviceSource = Literal[
    "web_fingerprintjs",
    "android_ssaid",
    "ios_idfv",
    "server_fallback",
]
ActionBand = Literal["TRUSTED_FAST_TRACK", "SOFT_VERIFY", "QC_HOLD", "MANUAL_REVIEW"]
DispositionMode = Literal["investigator", "support"]
OutcomeLabel = Literal[
    "CONFIRMED_FRAUD",
    "GENUINE_DEFECT",
    "COURIER_TAMPERED",
    "GENUINE_RETURN",
]
ModeBadge = Literal["LIVE_HINDSIGHT", "GROQ_ONLY_DEGRADED", "OFFLINE_FIXTURE_MODE"]


class OrderInfo(BaseModel):
    order_id: str = Field(..., min_length=1)
    sku: str = Field(..., min_length=1)
    product_category: str = Field(default="general")
    value: float = Field(..., ge=0.0)
    currency: str = Field(default="INR", min_length=3, max_length=6)
    dispatch_weight_g: float = Field(..., ge=0.0)
    expected_serial_hash: str | None = None


class IdentityHashes(BaseModel):
    """Per-merchant salted HMAC-SHA256 identity signals. Zero raw PII allowed."""

    customer_hash: str = Field(..., min_length=6)
    addr_hash: str = Field(..., min_length=6)
    payment_hash: str = Field(..., min_length=6)
    phone_hash: str = Field(..., min_length=6)
    device_hash: str = Field(..., min_length=6)
    device_source: DeviceSource = "server_fallback"
    integrity_passed: bool | None = None


class ClaimInfo(BaseModel):
    reason_code: str = Field(..., min_length=1)
    review_text: str = Field(default="")
    image_phash: str | None = None
    return_weight_g: float | None = Field(default=None, ge=0.0)
    returned_serial_hash: str | None = None
    days_since_delivery: int = Field(default=1, ge=0)


class LogisticsInfo(BaseModel):
    courier_partner: str | None = None
    hub_code: str | None = None
    qc_status: str | None = None


class ReturnEventV1(BaseModel):
    """Strict canonical return event emitted by every inbound store adapter."""

    schema_version: Literal["1.0"] = "1.0"
    event_id: str = Field(..., min_length=1)
    event_type: EventType
    source_platform: SourcePlatform
    merchant_id: str = Field(..., min_length=1)
    occurred_at: str = Field(..., min_length=10)
    order: OrderInfo
    identity_hashes: IdentityHashes
    claim: ClaimInfo
    logistics: LogisticsInfo = Field(default_factory=LogisticsInfo)
    data_origin: DataOrigin = "real_webhook"


class ScoreComponent(BaseModel):
    signal: str
    points: int
    reason: str
    source: Literal["deterministic", "hindsight_memory", "customer_protection"]


class StatelessComparison(BaseModel):
    decision: str
    reason: str
    blind_spots: list[str] = Field(default_factory=list)
    provider: str = "offline_baseline"


class EvidencePill(BaseModel):
    label: str
    category: Literal["memory_link", "policy_kb", "deterministic", "protection"]
    detail: str
    proof_count: int | None = None


class DecisionResult(BaseModel):
    event_id: str
    merchant_id: str
    order_id: str
    score: int = Field(..., ge=0, le=100)
    band: ActionBand
    recommended_action: str
    score_breakdown: list[ScoreComponent] = Field(default_factory=list)
    protection_badges: list[str] = Field(default_factory=list)
    evidence_pills: list[EvidencePill] = Field(default_factory=list)
    policy_citations: list[str] = Field(default_factory=list)
    disposition_mode: DispositionMode = "investigator"
    hindsight_narrative: str
    customer_message_draft: str | None = None
    stateless_ai_comparison: StatelessComparison
    mode_badge: ModeBadge
    recalled_memory_count: int = 0
    latency_ms: int = 0
    evaluated_at: str


class EvaluateClaimRequest(BaseModel):
    event: ReturnEventV1
    disposition_mode: DispositionMode = "investigator"
    persist: bool = True


class LiveJudgeClaimRequest(BaseModel):
    """Browser-triggered live test payload; raw PII is hashed server-side before Hindsight."""

    merchant_id: str = Field(default="demo-store-in")
    order_id: str = Field(default="")
    sku: str = Field(default="SKU-910-EARBUDS")
    product_category: str = Field(default="electronics")
    value: float = Field(default=3499.0, ge=0.0)
    currency: str = Field(default="INR")
    dispatch_weight_g: float = Field(default=320.0, ge=0.0)
    return_weight_g: float | None = Field(default=45.0, ge=0.0)
    reason_code: str = Field(default="ITEM_MISSING")
    review_text: str = Field(
        default="Opened outer box on arrival and the charging case + earbuds were missing."
    )
    days_since_delivery: int = Field(default=1, ge=0)
    customer_email: str = Field(default="buyer.alias@example.com")
    phone: str = Field(default="+91-9811100022")
    shipping_address: str = Field(default="Flat 402, Lotus Residency, Indiranagar, Bengaluru")
    payment_token: str = Field(default="upi_tok_test_991")
    browser_visitor_id: str = Field(default="fp_browser_demo_fallback")
    device_source: DeviceSource = "web_fingerprintjs"
    hub_code: str | None = Field(default="BLR-HUB-02")
    courier_partner: str | None = Field(default="Delhivery")
    image_base64: str | None = None
    expected_serial: str | None = None
    returned_serial: str | None = None
    disposition_mode: DispositionMode = "investigator"


class VerifiedOutcomeRequest(BaseModel):
    event_id: str
    merchant_id: str
    outcome: OutcomeLabel
    notes: str = Field(default="")
    reviewer: str = Field(default="ops_reviewer")


class VerifiedOutcomeResponse(BaseModel):
    event_id: str
    merchant_id: str
    order_id: str
    outcome: OutcomeLabel
    retained_to_hindsight: bool
    watchlist_refreshed: bool
    message: str


class SchemaMappingSpec(BaseModel):
    """Deterministic dot-path extraction specification generated once by Groq."""

    event_id_path: str
    order_id_path: str
    sku_path: str
    product_category_path: str | None = None
    value_path: str
    currency_path: str | None = None
    dispatch_weight_g_path: str | None = None
    return_weight_g_path: str | None = None
    reason_code_path: str
    review_text_path: str | None = None
    days_since_delivery_path: str | None = None
    customer_id_path: str
    address_path: str
    payment_id_path: str | None = None
    phone_path: str | None = None
    device_id_path: str | None = None
    hub_code_path: str | None = None
    courier_partner_path: str | None = None
    occurred_at_path: str | None = None


class AutoMapRequest(BaseModel):
    merchant_id: str = Field(..., min_length=1)
    sample_payload: dict[str, Any]
    save_mapping: bool = True
