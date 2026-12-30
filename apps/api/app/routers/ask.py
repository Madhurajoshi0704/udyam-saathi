from uuid import UUID

from fastapi import APIRouter

from app.core.security import CurrentUser
from app.db.session import tx
from app.schemas.api import AskIn, AskOut, Lang
from app.services import start_guide
from app.services.profile import get_profile
from app.services.ask import ask as ask_svc

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskOut)
def ask(body: AskIn, user_id: UUID = CurrentUser, trace: bool = False):
    with tx() as conn:
        return ask_svc(conn, user_id, body.question, body.lang, [h.model_dump() for h in body.history], trace,
                       body.replay.model_dump() if body.replay else None)


@router.get("/ask/starters", response_model=list[str])
def starters(lang: Lang, user_id: UUID = CurrentUser):
    """Questions to tap before she knows what to ask, suited to her kind of business."""
    with tx() as conn:
        row = get_profile(conn, user_id)
    return start_guide.starters(lang, (row or {}).get("sector"))
