"""Revenue impact and Merchant ROI estimation schemas."""

from typing import Literal

from pydantic import BaseModel, Field


class RoiEstimateRequest(BaseModel):
    monthly_orders: int = Field(default=10000, ge=100, le=50_000_000)
    aov: float = Field(default=1850.0, gt=0.0)
    currency: Literal["INR", "USD"] = "INR"
    return_rate_pct: float = Field(default=14.0, ge=0.5, le=80.0)
    estimated_abuse_share_of_returns_pct: float = Field(default=12.0, ge=0.5, le=60.0)
    gross_margin_pct: float = Field(default=38.0, ge=5.0, le=95.0)
    capture_rate_pct: float = Field(default=55.0, ge=10.0, le=90.0)
    false_positive_churn_cost_multiplier: float = Field(default=2.2, ge=0.5, le=10.0)
    ops_cost_per_manual_review: float = Field(default=45.0, ge=0.0)


class FormulaLine(BaseModel):
    metric: str
    formula: str
    value_formatted: str


class RoiEstimateResponse(BaseModel):
    currency: Literal["INR", "USD"]
    annual_orders: int
    annual_returns: int
    annual_abuse_exposure: float
    projected_fraud_prevented: float
    honest_customer_revenue_saved: float
    manual_ops_cost_saved: float
    manual_ops_hours_saved: float
    net_annual_roi_impact: float
    assumptions_note: str
    formula_breakdown: list[FormulaLine]
