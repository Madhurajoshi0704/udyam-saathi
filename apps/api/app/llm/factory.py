from app.core.config import get_settings
from app.llm.base import LLM
from app.llm.mock_llm import MockLLM


def get_llm() -> LLM:
    s = get_settings()
    if s.llm_provider == "anthropic":
        if not s.anthropic_api_key:
            raise RuntimeError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set")
        from app.llm.anthropic_llm import AnthropicLLM

        return AnthropicLLM(s.anthropic_api_key, s.anthropic_model)
    if s.llm_provider == "sarvam":
        if not s.sarvam_api_key:
            raise RuntimeError("LLM_PROVIDER=sarvam but SARVAM_API_KEY is not set")
        from app.llm.sarvam_llm import SarvamLLM

        return SarvamLLM(s.sarvam_api_key, s.sarvam_llm_model)
    return MockLLM()


def generate_or_fallback(task: str, system: str, user: str, schema: dict, context: dict):
    """For the two "fill the form" tasks: if the real model fails (network, credits, bad
    JSON), the keyword reader does the job instead, so she is never stuck. The audit log
    records which one answered (provider "mock")."""
    try:
        return get_llm().generate_json(task, system, user, schema, context)
    except Exception:
        return MockLLM().generate_json(task, system, user, schema, context)
