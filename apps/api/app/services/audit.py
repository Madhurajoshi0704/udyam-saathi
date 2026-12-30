"""Writes one ai_events row per AI call (responsible-AI audit trail)."""
import hashlib
import json
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb


def input_hash(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def log_ai_event(
    conn: Connection,
    *,
    user_id: UUID | None,
    task: str,
    provider: str,
    model: str,
    prompt_version: str,
    in_hash: str,
    output: dict,
    retrieved_ids: list[str] | None = None,
    cited_ids: list[str] | None = None,
    verifier_status: str = "n/a",
    verifier_reasons: list[str] | None = None,
    abstained: bool = False,
    latency_ms: int | None = None,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
) -> UUID:
    row = conn.execute(
        """INSERT INTO ai_events (user_id, task, provider, model, prompt_version, input_hash, retrieved_ids,
               cited_ids, output, verifier_status, verifier_reasons, abstained, latency_ms, tokens_in, tokens_out)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
        (
            user_id, task, provider, model, prompt_version, in_hash,
            [UUID(i) for i in (retrieved_ids or [])], [UUID(i) for i in (cited_ids or [])],
            Jsonb(json.loads(json.dumps(output, default=str))), verifier_status, verifier_reasons or [],
            abstained, latency_ms, tokens_in, tokens_out,
        ),
    ).fetchone()
    return row["id"]
