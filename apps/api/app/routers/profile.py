from uuid import UUID

from fastapi import APIRouter, Header, Query

from app.core.errors import ApiError
from app.core.security import CurrentUser, verify_pin
from app.db.session import tx
from app.schemas.api import BusinessProfile, ExtractIn, ExtractOut, Lang, ProfileOut
from app.services.profile_rules import FOLLOW_UPS
from app.services import otp
from app.services import profile as svc

router = APIRouter(tags=["profile"])


def _out(conn, user_id: UUID, row: dict, lang: str) -> ProfileOut:
    p = BusinessProfile.model_validate({k: row[k] for k in svc.PROFILE_FIELDS})
    items = svc.checklist(conn, user_id, row, lang) if row["confirmed_at"] else []
    return ProfileOut(profile=p, confirmed=row["confirmed_at"] is not None, checklist=items)


@router.post("/profile/extract", response_model=ExtractOut)
def extract(body: ExtractIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        draft, missing, next_q, event_id = svc.extract(conn, user_id, body.text, body.lang, body.current_profile)
    questions = {f: FOLLOW_UPS[f][body.lang] for f in missing}
    return ExtractOut(profile_draft=draft, missing_fields=missing, next_question=next_q, questions=questions, ai_event_id=event_id)


# Changing these on a confirmed profile changes her rules, schemes and documents, so she
# sees what will change and confirms it (a code by SMS, or her PIN while there is no SMS).
KEY_FIELDS = ("district", "product_summary", "sector")


def _key_change(stored: dict | None, new: BusinessProfile) -> bool:
    return bool(stored and stored["confirmed_at"]) and any(stored[f] != getattr(new, f) for f in KEY_FIELDS)


@router.post("/profile/preview")
def preview(body: BusinessProfile, lang: Lang = Query("en"), user_id: UUID = CurrentUser):
    """What a change would do, before she saves it: rules whose answer changes for her."""
    with tx() as conn:
        stored = svc.get_profile(conn, user_id)
        if not stored or not stored["confirmed_at"]:
            return {"needs_confirm": False, "changes": []}
        before = {i["record_key"]: i for i in svc.checklist(conn, user_id, stored, lang)}
        after = {i["record_key"]: i for i in svc.checklist(conn, user_id, {**stored, **body.model_dump()}, lang)}
    changes = []
    for key in sorted(set(before) | set(after)):
        b, a = before.get(key), after.get(key)
        if (b or {}).get("status") != (a or {}).get("status"):
            changes.append({"title": (a or b)["citation"]["title"], "before": (b or {}).get("status"), "after": (a or {}).get("status")})
    return {"needs_confirm": _key_change(stored, body), "changes": changes}


@router.put("/profile", response_model=ProfileOut)
def save(body: BusinessProfile, lang: Lang = Query("en"), confirm: bool = Query(True), user_id: UUID = CurrentUser,
         x_otp_request: UUID | None = Header(None), x_otp_code: str | None = Header(None), x_pin: str | None = Header(None)):
    with tx() as conn:
        stored = svc.get_profile(conn, user_id)
        ok = True
        if confirm and _key_change(stored, body):
            user = conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()
            if x_otp_request and x_otp_code:
                ok = otp.verify(conn, x_otp_request, x_otp_code, "profile_change") == user_id
            elif otp.channel_for(user) == "none" and x_pin:
                ok = verify_pin(user["pin_hash"], x_pin)
            else:
                raise ApiError(428, "CONFIRM_CHANGE", "Confirm this change with the code sent to your phone.")
        if ok:
            row = svc.save_profile(conn, user_id, body, confirm)
            out = _out(conn, user_id, row, lang)
    if not ok:   # after the transaction, so the wrong try is counted
        raise ApiError(401, "BAD_CODE", "That code or PIN is not right.")
    return out


@router.get("/me", response_model=ProfileOut | None)
def me(lang: Lang = Query("en"), user_id: UUID = CurrentUser):
    with tx() as conn:
        row = svc.get_profile(conn, user_id)
        return _out(conn, user_id, row, lang) if row else None


@router.get("/compliance/checklist", response_model=ProfileOut)
def checklist(lang: Lang = Query("en"), user_id: UUID = CurrentUser):
    with tx() as conn:
        row = svc.get_profile(conn, user_id)
        if not row or not row["confirmed_at"]:
            raise ApiError(409, "PROFILE_NOT_CONFIRMED", "Confirm your profile first")
        return _out(conn, user_id, row, lang)
