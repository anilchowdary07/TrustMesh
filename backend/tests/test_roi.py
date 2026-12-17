"""Tests for transparent merchant ROI & revenue impact math."""

from app.schemas.roi import RoiEstimateRequest
from app.scoring.roi import compute_merchant_roi


def test_roi_math_sanity_inr_and_usd() -> None:
    req = RoiEstimateRequest(
        monthly_orders=10_000,
        aov=2000.0,
        currency="INR",
        return_rate_pct=10.0,
        estimated_abuse_share_of_returns_pct=10.0,
        gross_margin_pct=40.0,
        capture_rate_pct=50.0,
        false_positive_churn_cost_multiplier=2.0,
        ops_cost_per_manual_review=50.0,
    )
    res = compute_merchant_roi(req)
    assert res.annual_orders == 120_000
    assert res.annual_returns == 12_000
    # 12,000 returns * 10% abuse * 2000 AOV = 2,400,000
    assert res.annual_abuse_exposure == 2_400_000.0
    # 50% capture rate = 1,200,000
    assert res.projected_fraud_prevented == 1_200_000.0
    assert res.honest_customer_revenue_saved > 0
    assert res.net_annual_roi_impact > res.projected_fraud_prevented
    assert len(res.formula_breakdown) == 4
    assert "₹" in res.formula_breakdown[0].value_formatted

    usd = compute_merchant_roi(RoiEstimateRequest(currency="USD", aov=100.0))
    assert "$" in usd.formula_breakdown[0].value_formatted
