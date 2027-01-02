import os

from dataclasses import dataclass, asdict

from google import genai
from google.genai import errors


DEFAULT_MODEL = "gemini-3.5-flash-lite"


# ==========================================
# Structured LLM response
# ==========================================

@dataclass(frozen=True)
class GeminiResponse:
    model: str
    text: str
    input_tokens: int | None
    output_tokens: int | None
    thinking_tokens: int | None
    total_tokens: int | None

    def to_dict(self):
        return asdict(self)


# ==========================================
# Gemini client
# ==========================================

class GeminiClient:

    def __init__(self):

        api_key = os.getenv(
            "GEMINI_API_KEY",
            "",
        ).strip()

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is not configured."
            )

        self.model = (
            os.getenv(
                "GEMINI_MODEL",
                DEFAULT_MODEL,
            ).strip()
            or DEFAULT_MODEL
        )

        self._client = genai.Client(
            api_key=api_key
        )

    def generate_text(
        self,
        prompt: str,
    ) -> GeminiResponse:

        if not isinstance(prompt, str):
            raise ValueError(
                "Prompt must be a string."
            )

        prompt = prompt.strip()

        if not prompt:
            raise ValueError(
                "Prompt cannot be empty."
            )

        try:
            response = (
                self._client.interactions.create(
                    model=self.model,
                    input=prompt,
                    store=False,
                    generation_config={
                        "thinking_level": "low",
                        "max_output_tokens": 1024,
                    },
                )
            )

        except errors.APIError as exc:
            raise RuntimeError(
                f"Gemini API request failed "
                f"with status {exc.code}."
            ) from None

        if response.status != "completed":
            raise RuntimeError(
                "Gemini generation did not complete."
            )

        text = response.output_text

        if not text or not text.strip():
            raise RuntimeError(
                "Gemini returned an empty response."
            )

        usage = response.usage

        return GeminiResponse(
            model=self.model,
            text=text.strip(),
            input_tokens=getattr(
                usage,
                "total_input_tokens",
                None,
            ),
            output_tokens=getattr(
                usage,
                "total_output_tokens",
                None,
            ),
            thinking_tokens=getattr(
                usage,
                "total_thought_tokens",
                None,
            ),
            total_tokens=getattr(
                usage,
                "total_tokens",
                None,
            ),
        )


# ==========================================
# Manual connection test
# ==========================================

def main():

    try:
        client = GeminiClient()

        result = client.generate_text(
            "You are the AI engine for Pi Growth Agent. "
            "In two short sentences, explain why a "
            "merchant should measure advertising "
            "profitability instead of only revenue."
        )

        print("=" * 50)
        print("GEMINI CONNECTION SUCCESSFUL")
        print("=" * 50)

        print(f"Model: {result.model}")

        print("\nAI Response:")
        print(result.text)

        print("\nToken Usage:")

        print(
            f"Input tokens: "
            f"{result.input_tokens}"
        )

        print(
            f"Output tokens: "
            f"{result.output_tokens}"
        )

        print(
            f"Thinking tokens: "
            f"{result.thinking_tokens}"
        )

        print(
            f"Total tokens: "
            f"{result.total_tokens}"
        )

        print("=" * 50)

    except (ValueError, RuntimeError) as exc:

        print("Gemini connection failed.")
        print(str(exc))

        raise SystemExit(1) from None


if __name__ == "__main__":
    main()