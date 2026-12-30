from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from app.core.security import CurrentUser
from app.db.session import tx
from app.schemas.api import Lang

router = APIRouter(prefix="/documents", tags=["documents"])
NAMES = {"launch_plan": "UdyamSaathi-Launch-Plan", "family_brief": "UdyamSaathi-Family-Brief"}


def _origin(request: Request) -> str:
    # Behind Vercel's proxy the public host arrives in X-Forwarded-Host.
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    return f"{proto}://{host.split(',')[0].strip()}"


@router.get("/{kind}.pdf")
def document(kind: Literal["launch_plan", "family_brief"], request: Request, lang: Lang = Query("en"), user_id: UUID = CurrentUser):
    # Imported here: the PDF library is the slowest import, and most cold starts never need it.
    from app.documents import service

    with tx() as conn:
        pdf = service.build(conn, user_id, kind, lang, _origin(request))
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{NAMES[kind]}.pdf"',
        "Cache-Control": "no-store",
    })
