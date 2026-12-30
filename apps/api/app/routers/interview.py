"""Loan interview practice. See services/interview.py for what the AI does and does not do."""
import base64
from uuid import UUID

from fastapi import APIRouter

from app.core.security import CurrentUser
from app.db.session import tx
from app.routers.voice import SpeakOut
from app.schemas.api import Lang
from app.schemas.interview import AnswerIn, AnswerOut, InterviewStart, SummaryIn, SummaryOut
from app.services import interview

router = APIRouter(prefix="/interview", tags=["interview"])


@router.get("", response_model=InterviewStart)
def start(lang: Lang, user_id: UUID = CurrentUser):
    with tx() as conn:
        return interview.start(conn, user_id, lang)


@router.post("/answer", response_model=AnswerOut)
def answer(body: AnswerIn, user_id: UUID = CurrentUser):
    said = f"{body.first_answer}\n{body.answer}" if body.first_answer else body.answer
    with tx() as conn:
        use_ai = interview.ai_allowed(conn, user_id)
    # The model can take seconds, so no database connection is held while it works.
    result, version, ms = interview.judge(body.question_id, said, body.follow_up, body.lang, use_ai)
    with tx() as conn:
        return interview.respond(conn, user_id, body, result, version, ms, said)


@router.post("/summary", response_model=SummaryOut)
def summary(body: SummaryIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        return interview.summary(conn, user_id, body.lang, body.answers)


@router.get("/voice/{line_id}", response_model=SpeakOut)
def voice(line_id: str, lang: Lang, user_id: UUID = CurrentUser):
    """The officer's fixed lines, spoken once by Sarvam and then served from the database."""
    text = interview.line_text(line_id, lang)
    key = interview.line_key(text, lang)
    with tx() as conn:
        kept = interview.cached_line(conn, key)
    if kept:
        return kept
    made = interview.speak_line(text, lang)
    if not made:
        return SpeakOut(audio_b64=None, mime=None)
    with tx() as conn:
        interview.keep_line(conn, key, *made)
    return SpeakOut(audio_b64=base64.b64encode(made[0]).decode(), mime=made[1])
