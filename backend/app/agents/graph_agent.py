import argparse
import json

from typing import TypedDict

from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from backend.app.agents.tool_calling import (
    ToolCallingAgent,
    get_gemini_tools,
    MAX_TOOL_CALLS,
)

from backend.app.agents.agent_runner import (
    MAX_LLM_REQUESTS,
    MAX_TOTAL_TOOL_CALLS,
    MAX_PROMPT_LENGTH,
)

from backend.app.agents.tools import (
    MerchantTools,
)

from backend.app.agents.agent_evaluation import (
    EVALUATION_CASES,
    evaluate_result,
)

from backend.app.database.connection import (
    SessionLocal,
)


# ==========================================
# LangGraph state definition
# ==========================================

class AgentState(TypedDict):

    question: str
    history: list[dict]

    tool_trace: list[dict]
    tool_cache: dict

    seen_call_ids: list[str]
    pending_calls: list[dict]

    token_counts: list[int | None]

    llm_requests: int

    answer: str
    result: dict


# ==========================================
# LangGraph growth agent
# ==========================================

class GraphGrowthAgent(ToolCallingAgent):

    # ======================================
    # Node 1: Gemini
    # ======================================

    def llm_node(
        self,
        state: AgentState,
    ):

        request_number = (
            state["llm_requests"] + 1
        )

        if request_number > MAX_LLM_REQUESTS:
            raise RuntimeError(
                "Maximum LLM request limit reached."
            )

        response = self._request(
            list(state["history"]),
            get_gemini_tools(),
        )

        if response.status not in (
            "completed",
            "requires_action",
        ):
            raise RuntimeError(
                "Gemini interaction failed "
                "to complete successfully."
            )

        calls = self._get_function_calls(
            response
        )

        if (
            calls
            and request_number == MAX_LLM_REQUESTS
        ):
            raise RuntimeError(
                "Maximum LLM request limit reached."
            )

        if len(calls) > MAX_TOOL_CALLS:
            raise RuntimeError(
                "Too many tool calls in one round."
            )

        if (
            len(state["tool_trace"])
            + len(calls)
            > MAX_TOTAL_TOOL_CALLS
        ):
            raise RuntimeError(
                "Total tool call limit exceeded."
            )

        pending_calls = [
            {
                "id": call.id,
                "name": call.name,
                "arguments": call.arguments,
            }
            for call in calls
        ]

        history = [
            *state["history"],
            *[
                step.model_dump()
                for step in (response.steps or [])
            ],
        ]

        token_counts = [
            *state["token_counts"],
            getattr(
                response.usage,
                "total_tokens",
                None,
            ),
        ]

        answer = ""

        if not calls:

            if response.status != "completed":
                raise RuntimeError(
                    "Final response is incomplete."
                )

            answer = (
                response.output_text or ""
            ).strip()

        return {
            "history": history,
            "pending_calls": pending_calls,
            "token_counts": token_counts,
            "llm_requests": request_number,
            "answer": answer,
        }

    # ======================================
    # Conditional routing
    # ======================================

    @staticmethod
    def route_after_llm(
        state: AgentState,
    ):

        if state["pending_calls"]:
            return "tools"

        return "finalize"

    # ======================================
    # Node 2: Execute business tools
    # ======================================

    def tools_node(
        self,
        state: AgentState,
        merchant_tools: MerchantTools,
    ):

        history = list(
            state["history"]
        )

        trace = list(
            state["tool_trace"]
        )

        cache = dict(
            state["tool_cache"]
        )

        seen_call_ids = set(
            state["seen_call_ids"]
        )

        for call in state["pending_calls"]:

            call_id = call["id"]
            tool_name = call["name"]
            arguments = call["arguments"]

            if (
                not call_id
                or call_id in seen_call_ids
            ):
                raise ValueError(
                    "Invalid or duplicate tool call ID."
                )

            seen_call_ids.add(call_id)

            if not isinstance(arguments, dict):
                raise ValueError(
                    "Invalid tool arguments."
                )

            cache_key = json.dumps(
                {
                    "tool": tool_name,
                    "arguments": arguments,
                },
                sort_keys=True,
                separators=(",", ":"),
            )

            cache_hit = cache_key in cache

            if cache_hit:

                result = cache[cache_key]

            else:

                try:
                    result = merchant_tools.execute(
                        tool_name,
                        arguments,
                    )

                except (ValueError, LookupError):
                    raise ValueError(
                        "Business tool request "
                        "was rejected."
                    ) from None

                cache[cache_key] = result

            trace.append(
                {
                    "round": state["llm_requests"],
                    "call_id": call_id,
                    "tool": tool_name,
                    "arguments": arguments,
                    "cache_hit": cache_hit,
                    "result": result,
                }
            )

            history.append(
                {
                    "type": "function_result",
                    "name": tool_name,
                    "call_id": call_id,
                    "result": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                result,
                                ensure_ascii=False,
                            ),
                        }
                    ],
                }
            )

        return {
            "history": history,
            "tool_trace": trace,
            "tool_cache": cache,
            "seen_call_ids": sorted(
                seen_call_ids
            ),
            "pending_calls": [],
        }

    # ======================================
    # Node 3: Finalize execution
    # ======================================

    def finalize_node(
        self,
        state: AgentState,
    ):

        if not state["tool_trace"]:
            raise RuntimeError(
                "No business evidence was retrieved."
            )

        if not state["answer"]:
            raise RuntimeError(
                "Gemini returned an empty answer."
            )

        token_counts = state["token_counts"]

        total_tokens = (
            sum(token_counts)
            if all(
                count is not None
                for count in token_counts
            )
            else None
        )

        result = {
            "status": "completed",
            "model": self.model,
            "question": state["question"],
            "answer": state["answer"],

            "llm_requests":
                state["llm_requests"],

            "tool_calls":
                state["tool_trace"],

            "total_tool_calls":
                len(state["tool_trace"]),

            "unique_tool_executions":
                len(state["tool_cache"]),

            "cache_hits": sum(
                call["cache_hit"]
                for call in state["tool_trace"]
            ),

            "total_tokens": total_tokens,
        }

        return {
            "result": result,
        }

    # ======================================
    # Construct the LangGraph workflow
    # ======================================

    def build_graph(
        self,
        merchant_tools: MerchantTools,
    ):

        graph = StateGraph(
            AgentState
        )

        def execute_tools(state):

            return self.tools_node(
                state,
                merchant_tools,
            )

        graph.add_node(
            "llm",
            self.llm_node,
        )

        graph.add_node(
            "tools",
            execute_tools,
        )

        graph.add_node(
            "finalize",
            self.finalize_node,
        )

        graph.add_edge(
            START,
            "llm",
        )

        graph.add_conditional_edges(
            "llm",
            self.route_after_llm,
            {
                "tools": "tools",
                "finalize": "finalize",
            },
        )

        graph.add_edge(
            "tools",
            "llm",
        )

        graph.add_edge(
            "finalize",
            END,
        )

        return graph.compile()

    # ======================================
    # Agent entry point
    # ======================================

    def run(
        self,
        prompt: str,
        merchant_tools: MerchantTools,
    ):

        if not isinstance(prompt, str):
            raise ValueError(
                "Question must be a string."
            )

        prompt = prompt.strip()

        if not prompt:
            raise ValueError(
                "Question cannot be empty."
            )

        if len(prompt) > MAX_PROMPT_LENGTH:
            raise ValueError(
                "Question exceeds maximum length."
            )

        initial_state: AgentState = {

            "question": prompt,

            "history": [
                {
                    "type": "user_input",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt,
                        }
                    ],
                }
            ],

            "tool_trace": [],
            "tool_cache": {},
            "seen_call_ids": [],
            "pending_calls": [],
            "token_counts": [],
            "llm_requests": 0,
            "answer": "",
            "result": {},
        }

        graph = self.build_graph(
            merchant_tools
        )

        final_state = graph.invoke(
            initial_state,
            config={
                "recursion_limit":
                    2 * MAX_LLM_REQUESTS + 3,
            },
        )

        return final_state["result"]


# ==========================================
# Manual LangGraph demonstration
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description="Run the LangGraph growth agent."
    )

    parser.add_argument(
        "--case",
        choices=list(EVALUATION_CASES),
        default="meera_campaigns",
    )

    args = parser.parse_args()

    case = EVALUATION_CASES[args.case]

    try:

        print("=" * 50)
        print("PI GROWTH AGENT")
        print("LangGraph execution mode")
        print("=" * 50)

        print(
            f"Merchant: {case['merchant_id']}"
        )

        print(
            "Executing graph workflow...",
            flush=True,
        )

        with SessionLocal() as session:

            merchant_tools = MerchantTools(
                session,
                case["merchant_id"],
            )

            agent = GraphGrowthAgent()

            result = agent.run(
                case["question"],
                merchant_tools,
            )

        evaluation = evaluate_result(
            result,
            args.case,
        )

        print("\nAGENT RESPONSE")
        print("-" * 50)
        print(result["answer"])

        print("\nTOOL EXECUTION TRACE")
        print("-" * 50)

        for call in result["tool_calls"]:

            print(
                f"Round {call['round']}: "
                f"{call['tool']}"
            )

            print(
                f"Arguments: "
                f"{call['arguments']}"
            )

            print(
                f"Cache hit: "
                f"{call['cache_hit']}"
            )

            print("-" * 50)

        print("\nEXECUTION METRICS")

        print(
            f"LLM requests: "
            f"{result['llm_requests']}"
        )

        print(
            f"Tool calls: "
            f"{result['total_tool_calls']}"
        )

        print(
            f"Total tokens: "
            f"{result['total_tokens']}"
        )

        print(
            f"Evidence evaluation score: "
            f"{evaluation['score_pct']}%"
        )

        print(
            "Graph execution completed."
        )

        if not evaluation["passed"]:
            raise SystemExit(1)

    except (ValueError, RuntimeError) as exc:

        print(
            f"Graph execution failed: {exc}"
        )

        raise SystemExit(1) from None


if __name__ == "__main__":
    main()