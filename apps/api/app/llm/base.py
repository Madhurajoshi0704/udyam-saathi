"""The LLM adapter. Every AI task goes through `LLM.generate_json`.

Swapping providers (Claude, Gemini, Sarvam) is one class each; the rest of the
code never imports a provider SDK. Each call returns parsed JSON + audit info.
"""
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"


@dataclass
class LLMResult:
    data: dict[str, Any]
    provider: str
    model: str
    tokens_in: int | None = None
    tokens_out: int | None = None


class LLM(Protocol):
    provider: str
    model: str

    def generate_json(self, task: str, system: str, user: str, schema: dict, context: dict) -> LLMResult: ...


def load_prompt(name: str) -> tuple[str, str]:
    """Returns (text, version). Version = file name + short hash, stored in ai_events."""
    text = (PROMPTS / f"{name}.md").read_text(encoding="utf-8")
    return text, f"{name}@{hashlib.sha256(text.encode()).hexdigest()[:8]}"
