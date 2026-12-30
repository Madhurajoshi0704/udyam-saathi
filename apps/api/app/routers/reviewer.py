"""Reviewer console API: list records, approve one. Human-in-the-loop, enforced by the DB."""
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends
from psycopg.errors import CheckViolation, UniqueViolation
from pydantic import BaseModel

from app.core.errors import ApiError
from app.core.security import require_reviewer
from app.db.session import tx

router = APIRouter(prefix="/reviewer", tags=["reviewer"], dependencies=[Depends(require_reviewer)])


@router.get("/records")
def list_records():
    with tx() as conn:
        return conn.execute(
            """SELECT r.id, r.record_key, r.version, r.kind, r.status, r.title_en, r.source_url,
                      r.effective_from, r.last_verified_on, rv.name AS reviewer
                 FROM rule_records r LEFT JOIN reviewers rv ON rv.id = r.reviewer_id
                ORDER BY r.record_key, r.version"""
        ).fetchall()


class ApproveIn(BaseModel):
    reviewer_id: UUID


@router.post("/records/{record_id}/approve")
def approve(record_id: UUID, body: ApproveIn):
    try:
        with tx() as conn:
            row = conn.execute(
                """UPDATE rule_records SET status = 'approved', reviewer_id = %s, last_verified_on = %s, updated_at = now()
                    WHERE id = %s AND status IN ('draft', 'in_review') RETURNING id, record_key, status""",
                (body.reviewer_id, date.today(), record_id),
            ).fetchone()
    except CheckViolation:
        raise ApiError(409, "REVIEWER_IS_DRAFTER", "The drafter cannot approve their own record")
    except UniqueViolation:
        raise ApiError(409, "ALREADY_APPROVED", "Another version of this rule is already approved; retire it first")
    if not row:
        raise ApiError(404, "NOT_FOUND", "No draft or in-review record with that id")
    return row


@router.get("/gaps")
def gaps(limit: int = 200):
    """Business questions Ask could not answer from a record, newest first, for new rules."""
    with tx() as conn:
        return conn.execute(
            "SELECT question, lang, kind, sector, reason, created_at FROM ask_gaps ORDER BY created_at DESC LIMIT %s",
            (min(max(limit, 1), 1000),),
        ).fetchall()
