"""A keyless, deterministic stand-in so the whole app runs before API keys exist.

It is honest about what it is (provider="mock") and every output still goes
through the same validation and verifier as a real model.
"""
import re

from app.llm.base import LLMResult
from app.services.costing_rules import rule_based_costing_extract
from app.services.interview_rules import rule_based_interview
from app.services.profile_rules import rule_based_extract

class MockLLM:
    provider = "mock"
    model = "mock-rules-v1"

    def generate_json(self, task: str, system: str, user: str, schema: dict, context: dict) -> LLMResult:
        lang = context.get("lang", "en")
        if task == "extract":
            data = rule_based_extract(context["text"])
        elif task == "extract_costs":
            data = rule_based_costing_extract(context["text"], context.get("service", False))
        elif task == "ask":
            recs = context["records"]
            if not recs:
                data = {"answerable": False, "cited_ids": []}
            else:
                data = {"answerable": True, "cited_ids": [str(recs[0]["id"])]}
        elif task == "sort":
            data = {"kind": "rule", "advice_question": None, "search_terms": []}
        elif task == "library":
            # The mock cannot read passages; Ask falls back to the partial answer.
            data = {"passage": "none", "quote": "", "answer": ""}
        elif task == "advice":
            # The mock cannot write advice; Ask then falls back to a plain refusal or partial answer.
            data = {"point_1": "", "point_2": "", "point_3": ""}
        elif task == "interview":
            data = rule_based_interview(context["question_id"], context["points"], context["text"])
        else:
            raise ValueError(f"mock has no task {task}")
        return LLMResult(data=data, provider=self.provider, model=self.model)
