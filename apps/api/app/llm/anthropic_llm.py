"""Claude via the official Anthropic SDK, with JSON-schema structured output."""
import json

import anthropic

from app.llm.base import LLMResult


class AnthropicLLM:
    provider = "anthropic"

    def __init__(self, api_key: str, model: str):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model

    def generate_json(self, task: str, system: str, user: str, schema: dict, context: dict) -> LLMResult:
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=4000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # if a safety classifier declines, the API retries on a fallback model
            system=system,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": user}],
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("llm_refused")
        text = next(b.text for b in response.content if b.type == "text")
        return LLMResult(
            data=json.loads(text),
            provider=self.provider,
            model=response.model,
            tokens_in=response.usage.input_tokens,
            tokens_out=response.usage.output_tokens,
        )
