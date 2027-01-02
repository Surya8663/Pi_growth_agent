import argparse

from backend.app.agents.agent_runner import (
    GrowthAgent,
    MAX_LLM_REQUESTS,
    MAX_TOTAL_TOOL_CALLS,
)

from backend.app.agents.tools import (
    MerchantTools,
)

from backend.app.database.connection import (
    SessionLocal,
)


# ==========================================
# Evaluation scenarios
# ==========================================

EVALUATION_CASES = {

    "meera_campaigns": {

        "merchant_id": "M001",

        "question": (
            "Identify all my campaigns and compare "
            "their profitability from 2026-12-01 "
            "to 2026-12-07, with refunds evaluated "
            "through 2026-12-08."
        ),

        "expected_evidence": [

            {
                "label": "Campaign discovery",
                "tool": "list_campaigns",
                "arguments": {},
                "fields": {},
            },

            {
                "label": "C001 profitability",
                "tool": "get_campaign_intelligence",
                "arguments": {
                    "campaign_id": "C001",
                },
                "fields": {
                    "campaign_id": "C001",
                    "start_date": "2026-12-01",
                    "end_date": "2026-12-07",
                    "refund_as_of": "2026-12-08",

                    "profitability."
                    "contribution_after_ads":
                        "10420.00",

                    "profitability.net_roas":
                        "12.86",
                },
            },

            {
                "label": "C002 profitability",
                "tool": "get_campaign_intelligence",
                "arguments": {
                    "campaign_id": "C002",
                },
                "fields": {
                    "campaign_id": "C002",
                    "start_date": "2026-12-01",
                    "end_date": "2026-12-07",
                    "refund_as_of": "2026-12-08",

                    "profitability."
                    "contribution_after_ads":
                        "-308.00",

                    "profitability.net_roas":
                        "1.29",
                },
            },
        ],
    },

    "aarav_payments": {

        "merchant_id": "M002",

        "question": (
            "Explain my gross payment collections, "
            "successful and pending refunds, "
            "and net collections."
        ),

        "expected_evidence": [
            {
                "label": "Payment reconciliation",
                "tool": "get_payment_summary",
                "arguments": {},
                "fields": {
                    "gross_collections_paise":
                        2100000,

                    "successful_refunds_paise":
                        470000,

                    "pending_refunds_paise":
                        30000,

                    "net_collections_paise":
                        1630000,
                },
            },
        ],
    },

    "vikram_attribution": {

        "merchant_id": "M003",

        "question": (
            "How many of my payment transactions "
            "have verified advertising attribution, "
            "and how much revenue is unattributed? "
            "Explain the difference."
        ),

        "expected_evidence": [
            {
                "label": "Attribution reconciliation",
                "tool": "get_attribution_summary",
                "arguments": {},
                "fields": {
                    "verified_transactions": 18,

                    "unattributed_transactions": 7,

                    "verified_revenue_paise":
                        645000,

                    "unattributed_revenue_paise":
                        325000,
                },
            },
        ],
    },
}


# ==========================================
# Nested field lookup
# ==========================================

MISSING = object()


def get_nested_value(
    data,
    field_path,
):

    value = data

    for field in field_path.split("."):

        if (
            not isinstance(value, dict)
            or field not in value
        ):
            return MISSING

        value = value[field]

    return value


# ==========================================
# Match expected tool evidence
# ==========================================

def matches_evidence(
    trace_item,
    expected,
):

    if trace_item.get("tool") != expected["tool"]:
        return False

    arguments = trace_item.get(
        "arguments",
        {},
    )

    if not isinstance(arguments, dict):
        return False

    for key, value in expected["arguments"].items():

        if arguments.get(key) != value:
            return False

    result = trace_item.get("result")

    if not isinstance(result, dict):
        return False

    for path, expected_value in (
        expected["fields"].items()
    ):

        actual_value = get_nested_value(
            result,
            path,
        )

        if actual_value != expected_value:
            return False

    return True


# ==========================================
# Deterministic agent evaluator
# ==========================================

def evaluate_result(
    result,
    case_name,
):

    if case_name not in EVALUATION_CASES:
        raise ValueError(
            "Unknown evaluation case."
        )

    case = EVALUATION_CASES[case_name]

    trace = result.get("tool_calls")

    valid_trace = (
        isinstance(trace, list)
        and bool(trace)
        and all(
            isinstance(item, dict)
            and isinstance(
                item.get("result"),
                dict,
            )
            for item in trace
        )
    )

    if not valid_trace:
        trace = []

    llm_requests = result.get(
        "llm_requests"
    )

    checks = {

        "Completed execution": (
            result.get("status")
            == "completed"
        ),

        "Answer present": (
            isinstance(
                result.get("answer"),
                str,
            )
            and bool(
                result["answer"].strip()
            )
        ),

        "Valid execution trace": valid_trace,

        "Merchant isolation": (
            valid_trace
            and all(
                item["result"].get(
                    "merchant_id"
                )
                == case["merchant_id"]
                for item in trace
            )
        ),

        "Execution limits": (
            type(llm_requests) is int
            and 1 <= llm_requests
            <= MAX_LLM_REQUESTS
            and 1 <= len(trace)
            <= MAX_TOTAL_TOOL_CALLS
        ),
    }

    # Verify scenario-specific evidence.

    for expected in case["expected_evidence"]:

        checks[expected["label"]] = any(

            matches_evidence(
                trace_item,
                expected,
            )

            for trace_item in trace
        )

    passed_checks = sum(
        checks.values()
    )

    total_checks = len(checks)

    return {
        "case": case_name,

        "merchant_id": case["merchant_id"],

        "passed": all(checks.values()),

        "passed_checks": passed_checks,

        "total_checks": total_checks,

        "score_pct": round(
            passed_checks
            / total_checks
            * 100,
            2,
        ),

        "checks": checks,

        "manual_answer_review_required": True,
    }


# ==========================================
# Live evaluation
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Evaluate Pi Growth Agent "
            "against synthetic business scenarios."
        )
    )

    parser.add_argument(
        "--case",
        choices=list(EVALUATION_CASES),
        default="vikram_attribution",
    )

    args = parser.parse_args()

    case = EVALUATION_CASES[args.case]

    try:

        print("=" * 50)
        print("PI GROWTH AGENT EVALUATION")
        print("=" * 50)

        print(f"Scenario: {args.case}")

        print(
            f"Merchant: "
            f"{case['merchant_id']}"
        )

        print(
            "Running live agent evaluation...",
            flush=True,
        )

        with SessionLocal() as session:

            merchant_tools = MerchantTools(
                session,
                case["merchant_id"],
            )

            agent = GrowthAgent()

            result = agent.run(
                case["question"],
                merchant_tools,
            )

        evaluation = evaluate_result(
            result,
            args.case,
        )

        print("\nAGENT ANSWER")
        print("-" * 50)
        print(result["answer"])

        print("\nEVALUATION RESULTS")
        print("-" * 50)

        for name, passed in (
            evaluation["checks"].items()
        ):

            status = (
                "PASS" if passed
                else "FAIL"
            )

            print(
                f"{name}: {status}"
            )

        print("-" * 50)

        print(
            f"Passed checks: "
            f"{evaluation['passed_checks']}/"
            f"{evaluation['total_checks']}"
        )

        print(
            f"Evidence evaluation score: "
            f"{evaluation['score_pct']}%"
        )

        print(
            f"LLM requests: "
            f"{result['llm_requests']}"
        )

        print(
            f"Total tokens: "
            f"{result['total_tokens']}"
        )

        print(
            "Final prose requires manual review."
        )

        print("=" * 50)

        if not evaluation["passed"]:
            raise SystemExit(1)

    except (ValueError, RuntimeError) as exc:

        print(
            f"Evaluation failed: {exc}"
        )

        raise SystemExit(1) from None


if __name__ == "__main__":
    main()