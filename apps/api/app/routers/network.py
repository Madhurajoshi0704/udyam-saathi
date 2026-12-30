from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.security import CurrentUser
from app.db.session import tx
from app.schemas.api import Lang
from app.services import network

router = APIRouter(prefix="/network", tags=["network"])


class IntroIn(BaseModel):
    ask: Literal["pricing", "fssai", "first_customers", "packaging", "loans"]
    lang: Lang


@router.get("")
def directory(lang: Lang = Query("en"), user_id: UUID = CurrentUser) -> dict:
    with tx() as conn:
        return network.directory(conn, user_id, lang)


@router.post("/{profile_id}/intro")
def intro(profile_id: UUID, body: IntroIn, user_id: UUID = CurrentUser) -> dict:
    with tx() as conn:
        return network.draft_intro(conn, user_id, profile_id, body.ask, body.lang)
