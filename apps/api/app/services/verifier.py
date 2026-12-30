"""The verifier for model-written number explanations.

fill_placeholders(): the model writes {{name}} where a number goes, code fills the value
from Number Guard, and any digit the model typed itself is rejected. Any failure means
we show the plain table instead. We never ask the model to "fix" its text.

(The Ask box no longer needs a verifier: the model there only picks records, and the
answer is written by code from checked text. See services/ask.py.)
"""
import re
from dataclasses import dataclass, field

from app.services.indian_numbers import to_ascii_digits


@dataclass
class VerifyResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)



PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-z0-9_.]+)\s*\}\}")


def fill_placeholders(template: str, values: dict[str, str]) -> tuple[str | None, VerifyResult]:
    reasons: list[str] = []
    # 1. The LLM may not write digits itself (outside placeholders).
    stripped = PLACEHOLDER_RE.sub("", template)
    if re.search(r"\d", to_ascii_digits(stripped)):
        reasons.append("llm_wrote_a_digit")
    # 2. Every placeholder must be one the engine produced.
    for name in PLACEHOLDER_RE.findall(template):
        if name not in values:
            reasons.append(f"unknown_placeholder:{name}")
    if reasons:
        return None, VerifyResult(False, reasons)
    return PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], template), VerifyResult(True)
