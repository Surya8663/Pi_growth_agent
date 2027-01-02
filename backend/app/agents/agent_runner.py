import json

from backend.app.agents.tool_calling import (
    ToolCallingAgent,
    get_gemini_tools,
    MAX_TOOL_CALLS,
)

from backend.app.agents.tools import (
    MerchantTools,
)

from backend.app.database.connection import (
    SessionLocal,
)


MAX_LLM_REQUESTS = 5
MAX_TOTAL_TOOL_CALLS = 8
MAX_PROMPT_LENGTH = 2000


# ==========================================
# Multi-step agent runner
# ==========================================

class GrowthAgent(ToolCallingAgent):

    def run(
        self,
        prompt: str,
        merchant_tools: MerchantTools,
    ):

        # ==================================
        # Validate merchant question
        # ==================================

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

        # ==================================
        # Initialize agent state
        # ==================================

        tools = get_gemini_tools()

        history = [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": prompt,
                    }
                ],
            }
        ]

        tool_trace = []
        tool_cache = {}
        token_counts = []
        seen_call_ids = set()

        # ==================================
        # Bounded agent execution loop
        # ==================================

        for request_number in range(
            1,
            MAX_LLM_REQUESTS + 1,
        ):

            response = self._request(
                list(history),
                tools,
            )

            token_counts.append(
                getattr(
                    response.usage,
                    "total_tokens",
                    None,
                )
            )

            if response.status not in (
                "completed",
                "requires_action",
            ):
                raise RuntimeError(
                    "Gemini interaction "
                    "did not complete successfully."
                )

            function_calls = (
                self._get_function_calls(
                    response
                )
            )

            # ==============================
            # Completion condition
            # ==============================

            if not function_calls:

                if not tool_trace:
                    raise RuntimeError(
                        "No business evidence "
                        "was retrieved."
                    )

                if response.status != "completed":
                    raise RuntimeError(
                        "Final response was incomplete."
                    )

                answer = response.output_text

                if not answer or not answer.strip():
                    raise RuntimeError(
                        "Gemini returned an empty answer."
                    )

                total_tokens = (
                    sum(token_counts)
                    if all(
                        count is not None
                        for count in token_counts
                    )
                    else None
                )

                return {
                    "status": "completed",
                    "model": self.model,
                    "question": prompt,
                    "answer": answer.strip(),
                    "llm_requests": request_number,
                    "tool_calls": tool_trace,
                    "total_tool_calls": len(
                        tool_trace
                    ),
                    "unique_tool_executions": len(
                        tool_cache
                    ),
                    "cache_hits": sum(
                        call["cache_hit"]
                        for call in tool_trace
                    ),
                    "total_tokens": total_tokens,
                }

            # ==============================
            # Execution limits
            # ==============================

            if request_number == MAX_LLM_REQUESTS:
                raise RuntimeError(
                    "Maximum LLM request limit reached."
                )

            if len(function_calls) > MAX_TOOL_CALLS:
                raise RuntimeError(
                    "Too many tool calls in one round."
                )

            if (
                len(tool_trace)
                + len(function_calls)
                > MAX_TOTAL_TOOL_CALLS
            ):
                raise RuntimeError(
                    "Total tool call limit exceeded."
                )

            # Preserve the original model steps.

            history.extend(
                step.model_dump()
                for step in response.steps
            )

            # ==============================
            # Execute requested tools
            # ==============================

            for call in function_calls:

                tool_name = call.name
                arguments = call.arguments
                call_id = call.id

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

                # Canonical cache key.
                # Argument ordering does not affect it.

                cache_key = json.dumps(
                    {
                        "tool": tool_name,
                        "arguments": arguments,
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                )

                cache_hit = cache_key in tool_cache

                if cache_hit:

                    result = tool_cache[cache_key]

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

                    tool_cache[cache_key] = result

                # ==========================
                # Record execution trace
                # ==========================

                tool_trace.append(
                    {
                        "round": request_number,
                        "call_id": call_id,
                        "tool": tool_name,
                        "arguments": arguments,
                        "cache_hit": cache_hit,
                        "result": result,
                    }
                )

                # ==========================
                # Return result to Gemini
                # ==========================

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

        raise RuntimeError(
            "Agent execution limit reached."
        )


# ==========================================
# Manual multi-step demonstration
# ==========================================

def main():

    try:

        print("=" * 50)
        print("PI GROWTH AGENT")
        print("Multi-step execution mode")
        print("=" * 50)

        with SessionLocal() as session:

            merchant_tools = MerchantTools(
                session,
                "M001",
            )

            agent = GrowthAgent()

            question = (
                "Identify all my advertising campaigns "
                "and compare their profitability "
                "from 2026-12-01 to 2026-12-07, "
                "using refunds through 2026-12-08. "
                "Explain which campaign is "
                "loss-making and recommend "
                "a cautious next step."
            )

            print(
                f"\nMerchant: M001\n"
                f"Question: {question}\n"
                "Running growth analysis...",
                flush=True,
            )

            result = agent.run(
                question,
                merchant_tools,
            )

            print("\nAGENT RESPONSE")
            print("-" * 50)
            print(result["answer"])

            print("\nTOOL EXECUTION TRACE")
            print("-" * 50)

            for call in result["tool_calls"]:

                print(
                    f"Round: {call['round']}"
                )

                print(
                    f"Tool: {call['tool']}"
                )

                print(
                    f"Arguments: "
                    f"{call['arguments']}"
                )

                print(
                    f"Cache hit: "
                    f"{call['cache_hit']}"
                )

                print(
                    json.dumps(
                        call["result"],
                        indent=2,
                        ensure_ascii=False,
                    )
                )

                print("-" * 50)

            print("\nEXECUTION METRICS")

            print(
                f"LLM requests: "
                f"{result['llm_requests']}"
            )

            print(
                f"Total tool calls: "
                f"{result['total_tool_calls']}"
            )

            print(
                f"Unique tool executions: "
                f"{result['unique_tool_executions']}"
            )

            print(
                f"Cache hits: "
                f"{result['cache_hits']}"
            )

            print(
                f"Total tokens: "
                f"{result['total_tokens']}"
            )

            print("=" * 50)

    except (ValueError, RuntimeError) as exc:

        print(
            f"Agent execution failed: {exc}"
        )

        raise SystemExit(1) from None


if __name__ == "__main__":
    main()