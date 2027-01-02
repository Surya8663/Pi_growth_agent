import argparse
import json
import re

from contextlib import contextmanager
from datetime import datetime, timezone

from pathlib import Path
from typing import TypedDict
from uuid import UUID

from langgraph.graph import StateGraph, START, END

from langgraph.types import interrupt, Command

from langgraph.checkpoint.sqlite import SqliteSaver

from backend.app.agents.checkpoint_agent import (
    CheckpointGrowthAgent,
    DEFAULT_CHECKPOINT_PATH,
)

from backend.app.agents.recommendation_engine import (
    generate_recommendations,
)

from backend.app.database.connection import (
    SessionLocal,
)


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_APPROVAL_PATH = (
    PROJECT_ROOT
    / "data"
    / "approval_checkpoints.db"
)

VALID_DECISIONS = (
    "approve",
    "reject",
)


# ==========================================
# Approval state
# ==========================================

class ApprovalState(TypedDict):

    merchant_id: str

    recommendation: dict

    status: str

    decision: str | None

    decided_at: str | None


# ==========================================
# Validate UUID
# ==========================================

def _normalize_uuid(value):

    try:

        return str(UUID(value))

    except (
        ValueError,
        TypeError,
        AttributeError,
    ):

        raise ValueError(
            "Invalid recommendation ID."
        ) from None


# ==========================================
# Human review node
# ==========================================

def review_node(state: ApprovalState):

    recommendation = state["recommendation"]

    # Pause and wait for a human decision.

    decision = interrupt(
        {
            "type": "MERCHANT_APPROVAL",

            "recommendation_id":
                recommendation["recommendation_id"],

            "campaign_name":
                recommendation["campaign_name"],

            "action":
                recommendation["action"],

            "budget_reduction_percent":
                recommendation[
                    "budget_reduction_percent"
                ],

            "evidence":
                recommendation["evidence"],

            "warnings":
                recommendation["warnings"],

            "allowed_decisions":
                list(VALID_DECISIONS),

            "execution_mode":
                "SIMULATION_ONLY",
        }
    )

    # Execution continues here after resume.

    if decision not in VALID_DECISIONS:

        raise ValueError(
            "Invalid approval decision."
        )

    status = (
        "APPROVED"
        if decision == "approve"
        else "REJECTED"
    )

    return {

        "status": status,

        "decision": decision,

        "decided_at": datetime.now(
            timezone.utc
        ).isoformat(),
    }


# ==========================================
# Construct approval graph
# ==========================================

def build_approval_graph(checkpointer):

    graph = StateGraph(ApprovalState)

    graph.add_node(
        "review",
        review_node,
    )

    graph.add_edge(
        START,
        "review",
    )

    graph.add_edge(
        "review",
        END,
    )

    return graph.compile(
        checkpointer=checkpointer
    )


# ==========================================
# Persistent approval service
# ==========================================

class ApprovalWorkflow:

    def __init__(
        self,
        checkpoint_path=DEFAULT_APPROVAL_PATH,
        analysis_checkpoint_path=DEFAULT_CHECKPOINT_PATH,
    ):

        self.checkpoint_path = Path(
            checkpoint_path
        )

        self.analysis_checkpoint_path = Path(
            analysis_checkpoint_path
        )

        self.checkpoint_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

    # ======================================
    # Merchant-scoped configuration
    # ======================================

    @staticmethod
    def _config(
        merchant_id,
        recommendation_id,
    ):

        if (
            not isinstance(merchant_id, str)
            or not re.fullmatch(
                r"M[0-9]{3}",
                merchant_id,
            )
        ):

            raise ValueError(
                "Invalid merchant ID."
            )

        recommendation_id = _normalize_uuid(
            recommendation_id
        )

        return {
            "configurable": {
                "thread_id": (
                    f"approval:{merchant_id}:"
                    f"{recommendation_id}"
                ),
            }
        }

    # ======================================
    # Open persistent approval graph
    # ======================================

    @contextmanager
    def _open_graph(self):

        with SqliteSaver.from_conn_string(
            str(self.checkpoint_path)
        ) as checkpointer:

            graph = build_approval_graph(
                checkpointer
            )

            yield graph

    # ======================================
    # Retrieve existing state
    # ======================================

    @staticmethod
    def _get_snapshot(graph, config):

        snapshot = graph.get_state(config)

        if not snapshot.values:

            raise LookupError(
                "Approval request not found."
            )

        return snapshot

    # ======================================
    # Create public approval summary
    # ======================================

    @staticmethod
    def _summarize(snapshot):

        state = snapshot.values

        recommendation = dict(
            state["recommendation"]
        )

        status = state["status"]

        if status == "PENDING_APPROVAL":

            has_interrupt = any(
                task.interrupts
                for task in snapshot.tasks
            )

            if (
                snapshot.next != ("review",)
                or not has_interrupt
            ):

                raise RuntimeError(
                    "Approval workflow is not "
                    "waiting correctly."
                )

        elif status not in (
            "APPROVED",
            "REJECTED",
        ) or snapshot.next:

            raise RuntimeError(
                "Invalid approval workflow state."
            )

        recommendation["status"] = status

        return {

            "merchant_id":
                state["merchant_id"],

            "recommendation_id":
                recommendation[
                    "recommendation_id"
                ],

            "status": status,

            "decision":
                state["decision"],

            "decided_at":
                state["decided_at"],

            "execution_status":
                "NOT_EXECUTED",

            "recommendation":
                recommendation,
        }

    # ======================================
    # Start an approval request
    # ======================================

    def start(
        self,
        session,
        merchant_id,
        run_id,
        recommendation_id,
        start_date="2026-12-01",
        end_date="2026-12-07",
        refund_as_of="2026-12-08",
    ):

        recommendation_id = _normalize_uuid(
            recommendation_id
        )

        config = self._config(
            merchant_id,
            recommendation_id,
        )

        # Retrieve trusted analysis from storage.
        # Never accept an arbitrary recommendation
        # object directly from the merchant.

        analysis_service = CheckpointGrowthAgent(
            self.analysis_checkpoint_path
        )

        saved_run = analysis_service.inspect_run(
            session,
            merchant_id,
            run_id,
        )

        generated = generate_recommendations(
            saved_run,
            merchant_id,
            start_date,
            end_date,
            refund_as_of,
        )

        recommendation = next(
            (
                item
                for item in generated[
                    "recommendations"
                ]
                if item["recommendation_id"]
                == recommendation_id
            ),
            None,
        )

        if recommendation is None:

            raise LookupError(
                "Recommendation not found."
            )

        with self._open_graph() as graph:

            existing = graph.get_state(config)

            # Do not recreate an existing approval.

            if existing.values:

                if (
                    existing.values[
                        "recommendation"
                    ] != recommendation
                ):

                    raise RuntimeError(
                        "Recommendation evidence "
                        "has changed."
                    )

                return self._summarize(
                    existing
                )

            initial_state: ApprovalState = {

                "merchant_id": merchant_id,

                "recommendation": recommendation,

                "status": "PENDING_APPROVAL",

                "decision": None,

                "decided_at": None,
            }

            graph.invoke(
                initial_state,
                config=config,
            )

            snapshot = self._get_snapshot(
                graph,
                config,
            )

            return self._summarize(
                snapshot
            )

    # ======================================
    # Inspect approval request
    # ======================================

    def inspect(
        self,
        merchant_id,
        recommendation_id,
    ):

        config = self._config(
            merchant_id,
            recommendation_id,
        )

        with self._open_graph() as graph:

            snapshot = self._get_snapshot(
                graph,
                config,
            )

            return self._summarize(
                snapshot
            )

    # ======================================
    # Submit merchant decision
    # ======================================

    def decide(
        self,
        merchant_id,
        recommendation_id,
        decision,
    ):

        if decision not in VALID_DECISIONS:

            raise ValueError(
                "Invalid approval decision."
            )

        config = self._config(
            merchant_id,
            recommendation_id,
        )

        with self._open_graph() as graph:

            snapshot = self._get_snapshot(
                graph,
                config,
            )

            summary = self._summarize(
                snapshot
            )

            if summary["status"] != (
                "PENDING_APPROVAL"
            ):

                # Repeating the same decision
                # returns its saved result.

                if summary["decision"] == decision:

                    return summary

                raise RuntimeError(
                    "Approval decision "
                    "has already been finalized."
                )

            graph.invoke(
                Command(resume=decision),
                config=config,
            )

            final_snapshot = self._get_snapshot(
                graph,
                config,
            )

            return self._summarize(
                final_snapshot
            )


# ==========================================
# Command-line interface
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Manage human-in-the-loop "
            "campaign approvals."
        )
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    for command in (
        "start",
        "inspect",
        "approve",
        "reject",
    ):

        subparser = commands.add_parser(
            command
        )

        subparser.add_argument(
            "--merchant",
            required=True,
            choices=[
                "M001",
                "M002",
                "M003",
            ],
        )

        subparser.add_argument(
            "--recommendation-id",
            required=True,
        )

        if command == "start":

            subparser.add_argument(
                "--run-id",
                required=True,
            )

            subparser.add_argument(
                "--start-date",
                default="2026-12-01",
            )

            subparser.add_argument(
                "--end-date",
                default="2026-12-07",
            )

            subparser.add_argument(
                "--refund-as-of",
                default="2026-12-08",
            )

    args = parser.parse_args()

    try:

        service = ApprovalWorkflow()

        print("=" * 50)

        print("PI GROWTH AGENT")

        print("Human-in-the-loop approval")

        print("=" * 50)

        if args.command == "start":

            with SessionLocal() as session:

                result = service.start(
                    session,
                    args.merchant,
                    args.run_id,
                    args.recommendation_id,
                    args.start_date,
                    args.end_date,
                    args.refund_as_of,
                )

        elif args.command == "inspect":

            result = service.inspect(
                args.merchant,
                args.recommendation_id,
            )

        else:

            result = service.decide(
                args.merchant,
                args.recommendation_id,
                args.command,
            )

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
            f"Approval workflow failed: {exc}"
        )

        raise SystemExit(1) from None


if __name__ == "__main__":
    main()