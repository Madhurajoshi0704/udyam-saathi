"""Sarvam's chat model (sarvam-105b) over plain HTTPS, with JSON-schema structured output.

Docs (checked 22 Dec 2026): https://docs.sarvam.ai/api-reference/chat/chat-completions
POST https://api.sarvam.ai/v1/chat/completions, OpenAI-style body and response.
The docs list both an api-subscription-key header and a Bearer token, so we send both.

Frugal by design: reasoning is kept low (our tasks are picking and placing, not thinking),
and max_tokens is small, because every answer here is a short JSON object.
"""
import json
import time
import re

import httpx

from app.llm.base import LLMResult

URL = "https://api.sarvam.ai/v1/chat/completions"
THINK = re.compile(r"<think>.*?</think>", re.DOTALL)
FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def parse_json(content: str) -> dict:
    """The schema should give clean JSON; this also survives a stray think block or code fence."""
    text = FENCE.sub("", THINK.sub("", content).strip()).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # A sentence before or after the object has been seen live; keep only the object.
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise
        data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("model did not return a JSON object")
    return data


def _strict_ok(schema: dict) -> bool:
    # Strict mode (as in OpenAI-style APIs) needs every property listed as required.
    # Schemas with optional fields go non-strict; our own validation still checks them.
    return set(schema.get("required", [])) == set(schema.get("properties", {}))


class SarvamLLM:
    provider = "sarvam"

    def __init__(self, api_key: str, model: str, client: httpx.Client | None = None):
        self.key, self.model = api_key, model
        self.http = client or httpx.Client(timeout=22)

    def generate_json(self, task: str, system: str, user: str, schema: dict, context: dict) -> LLMResult:
        # One quick retry when Sarvam is busy (429 or 5xx): with 8 people asking at once,
        # 7 of 8 asks failed in the rules thread's run. Timeouts are not retried, so one
        # ask stays inside the hosting limit of 30 seconds.
        # On 429 we wait as long as Retry-After asks, at most 6 seconds.
        for attempt in (1, 2):
            r = self._post(task, system, user, schema)
            if r.status_code == 429 or r.status_code >= 500:
                if attempt == 1:
                    try:
                        wait = min(float(r.headers.get("retry-after", 1.5)), 6.0)
                    except ValueError:
                        wait = 1.5
                    time.sleep(max(wait, 0.5))
                    continue
            break
        r.raise_for_status()
        body = r.json()
        content = body["choices"][0]["message"].get("content")
        if not content:
            raise RuntimeError("llm_empty")
        usage = body.get("usage") or {}
        return LLMResult(
            data=parse_json(content), provider=self.provider, model=body.get("model", self.model),
            tokens_in=usage.get("prompt_tokens"), tokens_out=usage.get("completion_tokens"),
        )

    def _post(self, task: str, system: str, user: str, schema: dict) -> httpx.Response:
        return self.http.post(
            URL,
            headers={"api-subscription-key": self.key, "Authorization": f"Bearer {self.key}"},
            json={
                "model": self.model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_schema", "json_schema": {"name": task, "schema": schema, "strict": _strict_ok(schema)}},
                # Low for every task: picking and sorting are now separate, simple calls, and
                # "medium" on the record pick made answers take 10 to 15 seconds.
                "reasoning_effort": "low",
                "temperature": 0.2,
                "max_tokens": 1500,   # 800 left no room once reasoning tokens are counted
            },
        )
