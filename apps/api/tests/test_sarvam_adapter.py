"""The Sarvam adapter without the network: request shape and parsing, so the live check
when the key arrives tests only Sarvam, not our code."""
import json

import httpx
import pytest

from app.llm.sarvam_llm import SarvamLLM, parse_json
from app.services.ask import PICK_SCHEMA


def _client(seen: list, content: str):
    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200, json={"model": "sarvam-105b", "choices": [{"message": {"content": content}}],
                                         "usage": {"prompt_tokens": 120, "completion_tokens": 9}})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_request_and_response():
    seen: list = []
    llm = SarvamLLM("k", "sarvam-105b", client=_client(seen, '{"answerable": true, "cited_ids": ["a"]}'))
    r = llm.generate_json("ask", "sys", "<question>q</question>", PICK_SCHEMA, {})
    body = json.loads(seen[0].content)
    assert str(seen[0].url) == "https://api.sarvam.ai/v1/chat/completions"
    assert seen[0].headers["api-subscription-key"] == "k"
    assert body["messages"][0] == {"role": "system", "content": "sys"}
    assert body["response_format"]["json_schema"]["strict"] is True
    assert r.data == {"answerable": True, "cited_ids": ["a"]} and (r.tokens_in, r.tokens_out) == (120, 9)


@pytest.mark.parametrize("raw", [
    '{"a": 1}', '```json\n{"a": 1}\n```', '<think>hmm</think>\n{"a": 1}',
])
def test_parse_survives_wrappers(raw):
    assert parse_json(raw) == {"a": 1}


def test_non_object_is_rejected():
    with pytest.raises(ValueError):
        parse_json("[1, 2]")
