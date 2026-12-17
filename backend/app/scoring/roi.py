"""Transparent formula-based e-commerce revenue & ROI impact calculator."""

from app.schemas.roi import FormulaLine, RoiEstimateRequest, RoiEstimateResponse


def _fmt_money(amount: float, currency: str) -> str:
    symbol = "₹" if currency == "INR" else "$"
    return f"{symbol}{amount:,.0f}"


def compute_merchant_roi(req: RoiEstimateRequest) -> RoiEstimateResponse:
    """Calculate annual leakage prevented, churn avoided, and ops savings from store inputs."""
    annual_orders = req.monthly_orders * 12
    annual_returns = round(annual_orders * (req.return_rate_pct / 100.0))

    # 1. Leakage side: abusive returns value
    annual_abuse_exposure = (
        annual_returns * (req.estimated_abuse_share_of_returns_pct / 100.0) * req.aov
    )
    projected_fraud_prevented = annual_abuse_exposure * (req.capture_rate_pct / 100.0)

    # 2. Churn side: honest buyers protected from blanket denials / harsh friction.
    # Conservative assumption: ~8% of non-abusive returns face unnecessary friction/false-positive
    # blocks without memory-backed de-biasing, and ReturnShield recovers ~60% of those buyers'
    # downstream LTV margin.
    honest_returns = max(0, annual_returns - round(
        annual_returns * (req.estimated_abuse_share_of_returns_pct / 100.0)
    ))
    at_risk_honest_returns = honest_returns * 0.08
    ltv_margin_per_buyer = (
        req.aov * (req.gross_margin_pct / 100.0) * req.false_positive_churn_cost_multiplier
    )
    honest_customer_revenue_saved = at_risk_honest_returns * 0.60 * ltv_margin_per_buyer

    # 3. Ops automation side: fast-tracking ~55% of honest returns saves ~10 minutes (0.167 hr)
    # of manual ticket/QC review per avoided review.
    reviews_automated = honest_returns * 0.55
    manual_ops_hours_saved = reviews_automated * (10.0 / 60.0)
    manual_ops_cost_saved = reviews_automated * req.ops_cost_per_manual_review * 0.40

    net_annual_roi_impact = (
        projected_fraud_prevented + honest_customer_revenue_saved + manual_ops_cost_saved
    )

    formulas = [
        FormulaLine(
            metric="Annual Abuse Exposure",
            formula=(
                f"{annual_returns:,} returns/yr × "
                f"{req.estimated_abuse_share_of_returns_pct:.1f}% abuse × "
                f"{_fmt_money(req.aov, req.currency)} AOV"
            ),
            value_formatted=_fmt_money(annual_abuse_exposure, req.currency),
        ),
        FormulaLine(
            metric="Projected Fraud Prevented",
            formula=f"Annual Abuse Exposure × {req.capture_rate_pct:.0f}% capture rate",
            value_formatted=_fmt_money(projected_fraud_prevented, req.currency),
        ),
        FormulaLine(
            metric="Honest Customer LTV Saved",
            formula=(
                f"{honest_returns:,} honest returns × 8% friction risk × 60% saved × "
                f"({req.gross_margin_pct:.0f}% margin × "
                f"{req.false_positive_churn_cost_multiplier:.1f}x LTV)"
            ),
            value_formatted=_fmt_money(honest_customer_revenue_saved, req.currency),
        ),
        FormulaLine(
            metric="Manual Ops Cost Saved",
            formula=(
                f"{int(reviews_automated):,} auto fast-tracks × 40% × "
                f"{_fmt_money(req.ops_cost_per_manual_review, req.currency)}/review"
            ),
            value_formatted=_fmt_money(manual_ops_cost_saved, req.currency),
        ),
    ]

    return RoiEstimateResponse(
        currency=req.currency,
        annual_orders=annual_orders,
        annual_returns=annual_returns,
        annual_abuse_exposure=round(annual_abuse_exposure, 2),
        projected_fraud_prevented=round(projected_fraud_prevented, 2),
        honest_customer_revenue_saved=round(honest_customer_revenue_saved, 2),
        manual_ops_cost_saved=round(manual_ops_cost_saved, 2),
        manual_ops_hours_saved=round(manual_ops_hours_saved, 1),
        net_annual_roi_impact=round(net_annual_roi_impact, 2),
        assumptions_note=(
            "Formula-based estimate driven by your inputs (55% default capture rate, 8% "
            "friction rate on non-abusive returns, 10 min saved per automated fast-track). "
            "Actual results depend on SKU mix and webhook telemetry quality."
        ),
        formula_breakdown=formulas,
    )
