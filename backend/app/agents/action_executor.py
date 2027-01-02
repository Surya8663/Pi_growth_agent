import argparse
import json
import re
import sqlite3

from contextlib import contextmanager, closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from backend.app.agents.approval_workflow import (
    ApprovalWorkflow,
    DEFAULT_APPROVAL_PATH,
)

from backend.app.agents.recommendation_engine import (
    BUDGET_REDUCTION_PERCENT,
    POLICY_VERSION,
)


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_EXECUTION_PATH = (
    PROJECT_ROOT
    / "data"
    / "action_executions.db"
)

# Demonstration budget limits, in paise.

MIN_SIMULATION_BUDGET = 100

MAX_SIMULATION_BUDGET = 100_000_000


# ==========================================
# Simulated action executor
# ==========================================

class ActionExecutor:

    def __init__(
        self,
        execution_path=DEFAULT_EXECUTION_PATH,
        approval_path=DEFAULT_APPROVAL_PATH,
    ):

        self.execution_path = Path(
            execution_path
        )

        self.execution_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.approval_service = ApprovalWorkflow(
            checkpoint_path=approval_path
        )

        self._initialize_database()

    # ======================================
    # Database connection
    # ======================================

    @contextmanager
    def _connect(self):

        with closing(
            sqlite3.connect(
                str(self.execution_path),
                timeout=10,
            )
        ) as connection:

            connection.row_factory = sqlite3.Row

            with connection:

                yield connection

    # ======================================
    # Initialize execution ledger
    # ======================================

    def _initialize_database(self):

        with self._connect() as connection:

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS
                action_executions (

                    merchant_id TEXT NOT NULL,

                    recommendation_id TEXT NOT NULL,

                    execution_id TEXT NOT NULL UNIQUE,

                    executed_at TEXT NOT NULL,

                    payload TEXT NOT NULL,

                    PRIMARY KEY (
                        merchant_id,
                        recommendation_id
                    )
                )
                """
            )

    # ======================================
    # Merchant validation
    # ======================================

    @staticmethod
    def _validate_merchant(merchant_id):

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

    # ======================================
    # Normalize recommendation ID
    # ======================================

    @staticmethod
    def _normalize_id(recommendation_id):

        try:

            return str(
                UUID(recommendation_id)
            )

        except (
            ValueError,
            TypeError,
            AttributeError,
        ):

            raise ValueError(
                "Invalid recommendation ID."
            ) from None

    # ======================================
    # Validate hypothetical budget
    # ======================================

    @staticmethod
    def _validate_budget(budget_paise):

        if type(budget_paise) is not int:

            raise ValueError(
                "Budget must be an integer "
                "amount in paise."
            )

        if not (
            MIN_SIMULATION_BUDGET
            <= budget_paise
            <= MAX_SIMULATION_BUDGET
        ):

            raise ValueError(
                "Budget outside simulation limits."
            )

    # ======================================
    # Validate approved recommendation
    # ======================================

    def _get_approved_recommendation(
        self,
        merchant_id,
        recommendation_id,
    ):

        approval = self.approval_service.inspect(
            merchant_id,
            recommendation_id,
        )

        if (
            approval["merchant_id"] != merchant_id
            or approval["recommendation_id"]
            != recommendation_id
        ):

            raise ValueError(
                "Approval identity mismatch."
            )

        if (
            approval["status"] != "APPROVED"
            or approval["decision"] != "approve"
            or not approval["decided_at"]
        ):

            raise RuntimeError(
                "Merchant approval is required."
            )

        recommendation = approval[
            "recommendation"
        ]

        if (
            recommendation["merchant_id"]
            != merchant_id

            or recommendation["recommendation_id"]
            != recommendation_id

            or recommendation["status"]
            != "APPROVED"
        ):

            raise ValueError(
                "Recommendation identity mismatch."
            )

        if recommendation["requires_approval"] is not True:

            raise RuntimeError(
                "Invalid approval requirement."
            )

        if recommendation["action"] != (
            "REDUCE_BUDGET_PERCENT"
        ):

            raise ValueError(
                "Unsupported campaign action."
            )

        if recommendation["execution_mode"] != (
            "SIMULATION_ONLY"
        ):

            raise RuntimeError(
                "Only simulated execution "
                "is permitted."
            )

        if recommendation["policy_version"] != (
            POLICY_VERSION
        ):

            raise RuntimeError(
                "Recommendation policy has changed."
            )

        reduction_percent = recommendation[
            "budget_reduction_percent"
        ]

        if (
            type(reduction_percent) is not int
            or reduction_percent
            != BUDGET_REDUCTION_PERCENT
        ):

            raise ValueError(
                "Invalid budget reduction."
            )

        return approval, recommendation

    # ======================================
    # Execute approved simulation
    # ======================================

    def execute(
        self,
        merchant_id,
        recommendation_id,
        baseline_budget_paise,
    ):

        self._validate_merchant(
            merchant_id
        )

        recommendation_id = self._normalize_id(
            recommendation_id
        )

        self._validate_budget(
            baseline_budget_paise
        )

        approval, recommendation = (
            self._get_approved_recommendation(
                merchant_id,
                recommendation_id,
            )
        )

        reduction_percent = recommendation[
            "budget_reduction_percent"
        ]

        # Calculate using integer money units.
        # The resulting budget is rounded down
        # to the nearest whole paise.

        simulated_budget_paise = (
            baseline_budget_paise
            * (100 - reduction_percent)
            // 100
        )

        difference_paise = (
            baseline_budget_paise
            - simulated_budget_paise
        )

        with self._connect() as connection:

            # Reserve the SQLite write transaction
            # before checking for existing execution.

            connection.execute(
                "BEGIN IMMEDIATE"
            )

            existing = connection.execute(
                """
                SELECT payload
                FROM action_executions
                WHERE merchant_id = ?
                AND recommendation_id = ?
                """,
                (
                    merchant_id,
                    recommendation_id,
                ),
            ).fetchone()

            # Prevent duplicate execution.

            if existing is not None:

                saved = json.loads(
                    existing["payload"]
                )

                if (
                    saved["baseline_budget_paise"]
                    != baseline_budget_paise
                ):

                    raise RuntimeError(
                        "Recommendation already "
                        "simulated with a different "
                        "baseline budget."
                    )

                return saved

            # Create immutable execution record.

            execution_id = str(uuid4())

            executed_at = datetime.now(
                timezone.utc
            ).isoformat()

            record = {

                "execution_id": execution_id,

                "recommendation_id":
                    recommendation_id,

                "merchant_id": merchant_id,

                "campaign_id":
                    recommendation["campaign_id"],

                "campaign_name":
                    recommendation["campaign_name"],

                "source_run_id":
                    recommendation["source_run_id"],

                "policy_version":
                    recommendation["policy_version"],

                "action":
                    recommendation["action"],

                "approval_status": "APPROVED",

                "approval_decided_at":
                    approval["decided_at"],

                "execution_status": "SIMULATED",

                "execution_mode":
                    "SIMULATION_ONLY",

                "baseline_type":
                    "HYPOTHETICAL_FUTURE_BUDGET",

                "currency": "INR",

                "baseline_budget_paise":
                    baseline_budget_paise,

                "budget_reduction_percent":
                    reduction_percent,

                "simulated_budget_paise":
                    simulated_budget_paise,

                "planned_budget_difference_paise":
                    difference_paise,

                "real_budget_changed": False,

                "executed_at": executed_at,

                "warnings": [
                    "SIMULATION_ONLY",
                    "NO_ACTUAL_CAMPAIGN_MODIFICATION",
                    "SAVINGS_NOT_REALIZED",
                    "FUTURE_PERFORMANCE_NOT_GUARANTEED",
                ],
            }

            connection.execute(
                """
                INSERT INTO action_executions (

                    merchant_id,

                    recommendation_id,

                    execution_id,

                    executed_at,

                    payload

                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    merchant_id,

                    recommendation_id,

                    execution_id,

                    executed_at,

                    json.dumps(
                        record,
                        ensure_ascii=False,
                    ),
                ),
            )

            return record

    # ======================================
    # Retrieve simulated execution
    # ======================================

    def inspect(
        self,
        merchant_id,
        recommendation_id,
    ):

        self._validate_merchant(
            merchant_id
        )

        recommendation_id = self._normalize_id(
            recommendation_id
        )

        with self._connect() as connection:

            row = connection.execute(
                """
                SELECT payload
                FROM action_executions
                WHERE merchant_id = ?
                AND recommendation_id = ?
                """,
                (
                    merchant_id,
                    recommendation_id,
                ),
            ).fetchone()

        if row is None:

            raise LookupError(
                "Action execution not found."
            )

        return json.loads(
            row["payload"]
        )

    # ======================================
    # Merchant-specific execution history
    # ======================================

    def history(self, merchant_id):

        self._validate_merchant(
            merchant_id
        )

        with self._connect() as connection:

            rows = connection.execute(
                """
                SELECT payload
                FROM action_executions
                WHERE merchant_id = ?
                ORDER BY executed_at DESC,
                         execution_id DESC
                """,
                (merchant_id,),
            ).fetchall()

        records = [
            json.loads(row["payload"])
            for row in rows
        ]

        return {

            "merchant_id": merchant_id,

            "execution_count": len(records),

            "executions": records,
        }


# ==========================================
# Command-line demonstration
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Execute and audit approved "
            "campaign simulations."
        )
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    for command in (
        "execute",
        "inspect",
        "history",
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

        if command != "history":

            subparser.add_argument(
                "--recommendation-id",
                required=True,
            )

        if command == "execute":

            subparser.add_argument(
                "--budget-paise",
                type=int,
                required=True,
            )

    args = parser.parse_args()

    try:

        service = ActionExecutor()

        print("=" * 50)

        print("PI GROWTH AGENT")

        print("Simulated action execution")

        print("=" * 50)

        if args.command == "execute":

            result = service.execute(
                args.merchant,
                args.recommendation_id,
                args.budget_paise,
            )

        elif args.command == "inspect":

            result = service.inspect(
                args.merchant,
                args.recommendation_id,
            )

        else:

            result = service.history(
                args.merchant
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
        sqlite3.Error,
    ) as exc:

        print(
            f"Action execution failed: {exc}"
        )

        raise SystemExit(1) from None


if __name__ == "__main__":
    main()