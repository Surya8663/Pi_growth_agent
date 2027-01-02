import argparse
import json

from datetime import date
from decimal import Decimal, InvalidOperation

from uuid import UUID, uuid5, NAMESPACE_URL

from backend.app.agents.checkpoint_agent import (
    CheckpointGrowthAgent,
)

from backend.app.database.connection import (
    SessionLocal,
)


# ==========================================
# Recommendation policy
# ==========================================

MIN_VERIFIED_ORDERS = 3

BUDGET_REDUCTION_PERCENT = 20

POLICY_VERSION = "1.0"


# ==========================================
# Financial value validation
# ==========================================

def _decimal(value):

    try:

        number = Decimal(str(value))

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        raise ValueError(
            "Invalid financial evidence."
        ) from None

    if not number.is_finite():

        raise ValueError(
            "Non-finite financial evidence."
        )

    return number


# ==========================================
# Reporting-period validation
# ==========================================

def _validate_period(
    start_date,
    end_date,
    refund_as_of,
):

    try:

        start = date.fromisoformat(start_date)

        end = date.fromisoformat(end_date)

        cutoff = date.fromisoformat(refund_as_of)

    except (ValueError, TypeError):

        raise ValueError(
            "Invalid reporting dates."
        ) from None

    if start > end:

        raise ValueError(
            "Invalid reporting period."
        )

    if cutoff < end:

        raise ValueError(
            "Invalid refund cutoff."
        )


# ==========================================
# Recommendation engine
# ==========================================

def generate_recommendations(
    saved_run: dict,
    merchant_id: str,
    start_date: str,
    end_date: str,
    refund_as_of: str,
):

    """
    Generate recommendations using trusted,
    server-side checkpoint results.

    Do not pass client-supplied agent results
    directly into this function.
    """

    _validate_period(
        start_date,
        end_date,
        refund_as_of,
    )

    # ======================================
    # Validate execution ownership
    # ======================================

    if saved_run.get("merchant_id") != merchant_id:

        raise ValueError(
            "Merchant evidence mismatch."
        )

    if saved_run.get("status") != "completed":

        raise ValueError(
            "Agent execution is not completed."
        )

    result = saved_run.get("result")

    if (
        not isinstance(result, dict)
        or result.get("status") != "completed"
    ):

        raise ValueError(
            "Completed analysis is required."
        )

    run_id = str(
        UUID(saved_run["run_id"])
    )

    trace = result.get("tool_calls")

    if not isinstance(trace, list) or not trace:

        raise ValueError(
            "Business evidence is required."
        )

    # ======================================
    # Extract trusted campaign reports
    # ======================================

    campaign_reports = {}

    for call in trace:

        report = call.get("result")

        if not isinstance(report, dict):

            raise ValueError(
                "Invalid tool evidence."
            )

        if report.get("merchant_id") != merchant_id:

            raise ValueError(
                "Merchant evidence mismatch."
            )

        if call.get("tool") != (
            "get_campaign_intelligence"
        ):

            continue

        # Only use the requested reporting window.

        if (
            report.get("start_date") != start_date
            or report.get("end_date") != end_date
            or report.get("refund_as_of") != refund_as_of
        ):

            continue

        campaign_id = report.get("campaign_id")

        if not isinstance(campaign_id, str):

            raise ValueError(
                "Invalid campaign evidence."
            )

        # Deduplicate repeated or cached tool results.

        if campaign_id in campaign_reports:

            if campaign_reports[campaign_id] != report:

                raise ValueError(
                    "Conflicting campaign evidence."
                )

            continue

        campaign_reports[campaign_id] = report

    # ======================================
    # Apply deterministic business rules
    # ======================================

    recommendations = []

    for campaign_id, report in campaign_reports.items():

        if report.get("profitability_status") != (
            "NEGATIVE_CONTRIBUTION"
        ):

            continue

        profitability = report["profitability"]

        contribution = _decimal(
            profitability["contribution_after_ads"]
        )

        ad_spend = _decimal(
            report["ad_spend"]
        )

        pending_refunds = _decimal(
            report["pending_refunds"]
        )

        orders = report["verified_paid_orders"]

        if type(orders) is not int or orders < 0:

            raise ValueError(
                "Invalid order count."
            )

        if contribution >= 0:

            continue

        if ad_spend <= 0:

            continue

        if orders < MIN_VERIFIED_ORDERS:

            continue

        if pending_refunds != 0:

            continue

        net_roas_value = profitability.get(
            "net_roas"
        )

        break_even_value = profitability.get(
            "break_even_roas"
        )

        if (
            net_roas_value is None
            or break_even_value is None
        ):

            continue

        net_roas = _decimal(
            net_roas_value
        )

        break_even_roas = _decimal(
            break_even_value
        )

        if (
            net_roas < 0
            or break_even_roas <= 0
            or net_roas >= break_even_roas
        ):

            continue

        # ==================================
        # Create stable recommendation ID
        # ==================================

        recommendation_id = str(
            uuid5(
                NAMESPACE_URL,
                (
                    f"pi-growth:{merchant_id}:"
                    f"{run_id}:{campaign_id}:"
                    f"{start_date}:{end_date}:"
                    f"{refund_as_of}:"
                    f"{POLICY_VERSION}:"
                    "REDUCE_BUDGET_PERCENT"
                ),
            )
        )

        # ==================================
        # Build structured recommendation
        # ==================================

        recommendation = {

            "recommendation_id":
                recommendation_id,

            "source_run_id": run_id,

            "merchant_id": merchant_id,

            "campaign_id": campaign_id,

            "campaign_name":
                report["campaign_name"],

            "policy_version": POLICY_VERSION,

            "status": "PENDING_APPROVAL",

            "action": "REDUCE_BUDGET_PERCENT",

            "budget_reduction_percent":
                BUDGET_REDUCTION_PERCENT,

            "requires_approval": True,

            "execution_mode": "SIMULATION_ONLY",

            "reason": (
                "The campaign is generating "
                "negative contribution and its "
                "net ROAS is below break-even ROAS."
            ),

            "evidence": {

                "start_date": start_date,

                "end_date": end_date,

                "refund_as_of": refund_as_of,

                "historical_ad_spend":
                    str(ad_spend),

                "contribution_after_ads":
                    str(contribution),

                "net_roas":
                    str(net_roas),

                "break_even_roas":
                    str(break_even_roas),

                "verified_paid_orders":
                    orders,

                "pending_refunds":
                    str(pending_refunds),
            },

            "warnings": [

                *report.get("warnings", []),

                "LIMITED_OBSERVATION_WINDOW",

                "FUTURE_SAVINGS_NOT_GUARANTEED",

                "MERCHANT_APPROVAL_REQUIRED",

                "NO_REAL_BUDGET_CHANGE",
            ],
        }

        recommendations.append(
            recommendation
        )

    return {
        "merchant_id": merchant_id,
        "source_run_id": run_id,
        "policy_version": POLICY_VERSION,

        "recommendation_count": len(
            recommendations
        ),

        "recommendations": recommendations,
    }


# ==========================================
# Manual demonstration
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Generate evidence-based "
            "campaign recommendations."
        )
    )

    parser.add_argument(
        "--merchant",
        required=True,
        choices=["M001", "M002", "M003"],
    )

    parser.add_argument(
        "--run-id",
        required=True,
    )

    parser.add_argument(
        "--start-date",
        default="2026-12-01",
    )

    parser.add_argument(
        "--end-date",
        default="2026-12-07",
    )

    parser.add_argument(
        "--refund-as-of",
        default="2026-12-08",
    )

    args = parser.parse_args()

    try:

        service = CheckpointGrowthAgent()

        with SessionLocal() as session:

            saved_run = service.inspect_run(
                session,
                args.merchant,
                args.run_id,
            )

        result = generate_recommendations(
            saved_run,
            args.merchant,
            args.start_date,
            args.end_date,
            args.refund_as_of,
        )

        print("=" * 50)
        print("PI GROWTH AGENT")
        print("Campaign recommendation engine")
        print("=" * 50)

        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False,
            )
        )

    except (
        ValueError,
        LookupError,
        RuntimeError,
    ) as exc:

        print(
            f"Recommendation generation failed: {exc}"
        )

        raise SystemExit(1) from None


if __name__ == "__main__":
    main()