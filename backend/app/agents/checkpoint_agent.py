import argparse
import json
import re

from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

from langgraph.checkpoint.sqlite import SqliteSaver

from backend.app.agents.graph_agent import (
    GraphGrowthAgent,
)

from backend.app.agents.agent_runner import (
    MAX_LLM_REQUESTS,
)

from backend.app.agents.tools import MerchantTools

from backend.app.agents.agent_evaluation import (
    EVALUATION_CASES,
)

from backend.app.database.connection import (
    SessionLocal,
)


# ==========================================
# Checkpoint database configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_CHECKPOINT_PATH = (
    PROJECT_ROOT
    / "data"
    / "agent_checkpoints.db"
)

RECURSION_LIMIT = 2 * MAX_LLM_REQUESTS + 3


# ==========================================
# Persistent growth agent
# ==========================================

class CheckpointGrowthAgent:

    def __init__(
        self,
        checkpoint_path=DEFAULT_CHECKPOINT_PATH,
    ):

        self.checkpoint_path = Path(
            checkpoint_path
        )

        self.checkpoint_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.agent = GraphGrowthAgent()

    # ======================================
    # Merchant-scoped execution configuration
    # ======================================

    @staticmethod
    def _config(
        merchant_id: str,
        run_id: str,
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

        try:

            normalized_id = str(UUID(run_id))

        except (ValueError, TypeError, AttributeError):

            raise ValueError(
                "Invalid execution ID."
            ) from None

        thread_id = (
            f"{merchant_id}:{normalized_id}"
        )

        return {
            "configurable": {
                "thread_id": thread_id,
            },
            "recursion_limit": RECURSION_LIMIT,
        }

    # ======================================
    # Open persistent graph
    # ======================================

    @contextmanager
    def _open_graph(
        self,
        session,
        merchant_id: str,
    ):

        merchant_tools = MerchantTools(
            session,
            merchant_id,
        )

        with SqliteSaver.from_conn_string(
            str(self.checkpoint_path)
        ) as checkpointer:

            graph = self.agent.build_graph(
                merchant_tools,
                checkpointer=checkpointer,
            )

            yield graph

    # ======================================
    # Retrieve existing checkpoint safely
    # ======================================

    @staticmethod
    def _get_snapshot(
        graph,
        config,
    ):

        snapshot = graph.get_state(config)

        if not snapshot.values:

            raise LookupError(
                "Execution not found."
            )

        return snapshot

    # ======================================
    # Public execution summary
    # ======================================

    @staticmethod
    def _summarize(
        snapshot,
        merchant_id: str,
        run_id: str,
    ):

        state = snapshot.values

        result = state.get("result") or {}

        has_error = any(
            getattr(task, "error", None)
            is not None
            for task in snapshot.tasks
        )

        if (
            result.get("status") == "completed"
            and not snapshot.next
        ):

            status = "completed"

        elif has_error:

            status = "failed"

        elif snapshot.next:

            status = "paused"

        else:

            status = "failed"

        return {
            "run_id": str(UUID(run_id)),
            "merchant_id": merchant_id,
            "status": status,

            "question": state.get("question"),

            "model": state.get("model_name"),

            "llm_requests": state.get(
                "llm_requests",
                0,
            ),

            "total_tool_calls": len(
                state.get("tool_trace", [])
            ),

            "next_nodes": list(snapshot.next),

            "pending_tools": [
                call["name"]
                for call in state.get(
                    "pending_calls",
                    [],
                )
            ],

            "result": (
                result
                if status == "completed"
                else None
            ),
        }

    # ======================================
    # Start a new persistent execution
    # ======================================

    def start(
        self,
        session,
        merchant_id: str,
        prompt: str,
    ):

        initial_state = (
            self.agent.create_initial_state(
                prompt
            )
        )

        run_id = str(uuid4())

        config = self._config(
            merchant_id,
            run_id,
        )

        with self._open_graph(
            session,
            merchant_id,
        ) as graph:

            # Pause before the first tool execution.
            # LangGraph persists the preceding state.

            graph.invoke(
                initial_state,
                config=config,
                interrupt_before=["tools"],
            )

            snapshot = self._get_snapshot(
                graph,
                config,
            )

            return self._summarize(
                snapshot,
                merchant_id,
                run_id,
            )

    # ======================================
    # Inspect an existing execution
    # ======================================

    def inspect_run(
        self,
        session,
        merchant_id: str,
        run_id: str,
    ):

        config = self._config(
            merchant_id,
            run_id,
        )

        with self._open_graph(
            session,
            merchant_id,
        ) as graph:

            snapshot = self._get_snapshot(
                graph,
                config,
            )

            return self._summarize(
                snapshot,
                merchant_id,
                run_id,
            )

    # ======================================
    # Resume an existing execution
    # ======================================

    def resume(
        self,
        session,
        merchant_id: str,
        run_id: str,
    ):

        config = self._config(
            merchant_id,
            run_id,
        )

        with self._open_graph(
            session,
            merchant_id,
        ) as graph:

            snapshot = self._get_snapshot(
                graph,
                config,
            )

            summary = self._summarize(
                snapshot,
                merchant_id,
                run_id,
            )

            # Do not execute a completed run again.

            if summary["status"] == "completed":

                return summary

            if (
                summary["status"] != "paused"
                or snapshot.next != ("tools",)
            ):

                raise RuntimeError(
                    "Execution cannot be resumed "
                    "from its current state."
                )

            saved_model = snapshot.values.get(
                "model_name"
            )

            if saved_model != self.agent.model:

                raise RuntimeError(
                    "Gemini model changed. "
                    "Resume using the original model."
                )

            # None means continue from the checkpoint,
            # rather than start a new execution.

            graph.invoke(
                None,
                config=config,
            )

            final_snapshot = self._get_snapshot(
                graph,
                config,
            )

            return self._summarize(
                final_snapshot,
                merchant_id,
                run_id,
            )


# ==========================================
# Command-line demonstration
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Start, inspect or resume "
            "a persistent Pi Growth Agent execution."
        )
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    start_parser = commands.add_parser("start")

    start_parser.add_argument(
        "--case",
        choices=list(EVALUATION_CASES),
        default="meera_campaigns",
    )

    for command in ("inspect", "resume"):

        command_parser = commands.add_parser(
            command
        )

        command_parser.add_argument(
            "--merchant",
            required=True,
            choices=["M001", "M002", "M003"],
        )

        command_parser.add_argument(
            "--run-id",
            required=True,
        )

    args = parser.parse_args()

    try:

        service = CheckpointGrowthAgent()

        print("=" * 50)
        print("PI GROWTH AGENT")
        print("Persistent execution mode")
        print("=" * 50)

        with SessionLocal() as session:

            if args.command == "start":

                case = EVALUATION_CASES[args.case]

                result = service.start(
                    session,
                    case["merchant_id"],
                    case["question"],
                )

            elif args.command == "inspect":

                result = service.inspect_run(
                    session,
                    args.merchant,
                    args.run_id,
                )

            else:

                result = service.resume(
                    session,
                    args.merchant,
                    args.run_id,
                )

        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False,
            )
        )

        print("\nCheckpoint database:")
        print(service.checkpoint_path)

    except (
        ValueError,
        LookupError,
        RuntimeError,
    ) as exc:

        print(f"Execution failed: {exc}")

        raise SystemExit(1) from None


if __name__ == "__main__":
    main()