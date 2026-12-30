from uuid import UUID

from fastapi import APIRouter

from app.core.security import CurrentUser
from app.db.session import tx
from app.schemas.api import CostingIn, CostingOut, CostsSaidIn
from app.services import costing

router = APIRouter(tags=["costing"])


@router.post("/costing", response_model=CostingOut)
def run_costing(body: CostingIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        return costing.run(conn, user_id, body.product_name, body.inputs, body.lang, body.service)


@router.post("/costing/extract")
def extract_costs(body: CostsSaidIn, user_id: UUID = CurrentUser) -> dict:
    """What she said about her costs -> a draft she checks on the Numbers form."""
    with tx() as conn:
        return costing.extract_costs(conn, user_id, body.text, body.lang, body.service)
