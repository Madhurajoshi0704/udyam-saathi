from uuid import UUID

from fastapi import APIRouter, Request

from app.core.security import CurrentUser
from app.db.session import tx
from app.schemas.sell import (
    CatalogueIn, CatalogueOut, ExpenseIn, ExpenseOut, GoalIn, OrderOut, OrderStatusIn, PreorderIn,
    PreorderReceipt, ProductIn, ProductOut, Progress, PublicCatalogue,
)
from app.services import sell as svc

router = APIRouter(tags=["sell"])
public = APIRouter(prefix="/public", tags=["public"])


@router.get("/catalogue", response_model=CatalogueOut)
def get_catalogue(user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.get_catalogue(conn, user_id)


@router.post("/catalogue/publish", response_model=CatalogueOut)
def publish(body: CatalogueIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.publish(conn, user_id, body.title)


@router.post("/catalogue/unpublish", response_model=CatalogueOut)
def unpublish(user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.unpublish(conn, user_id)


@router.post("/products", response_model=ProductOut)
def add_product(body: ProductIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.save_product(conn, user_id, body)


@router.put("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: UUID, body: ProductIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.save_product(conn, user_id, body, product_id)


@router.get("/orders", response_model=list[OrderOut])
def orders(user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.list_orders(conn, user_id)


@router.put("/orders/{order_id}/status", status_code=204)
def order_status(order_id: UUID, body: OrderStatusIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        svc.set_order_status(conn, user_id, order_id, body.status)


@router.get("/expenses", response_model=list[ExpenseOut])
def expenses(user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.list_expenses(conn, user_id)


@router.post("/expenses", response_model=ExpenseOut)
def add_expense(body: ExpenseIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.add_expense(conn, user_id, body)


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: UUID, user_id: UUID = CurrentUser):
    with tx() as conn:
        svc.delete_expense(conn, user_id, expense_id)


@router.put("/goal", response_model=Progress)
def set_goal(body: GoalIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        svc.set_goal(conn, user_id, body)
        return svc.get_progress(conn, user_id)


@router.get("/progress", response_model=Progress)
def progress(user_id: UUID = CurrentUser):
    with tx() as conn:
        return svc.get_progress(conn, user_id)


# ---------- no login: the page her customers open from WhatsApp ----------
@public.get("/c/{slug}", response_model=PublicCatalogue)
def public_catalogue(slug: str):
    with tx() as conn:
        return svc.public_catalogue(conn, slug)


@public.post("/c/{slug}/preorders", response_model=PreorderReceipt, status_code=201)
def place_preorder(slug: str, body: PreorderIn, request: Request):
    # Behind Vercel the sender's address is the first entry of X-Forwarded-For.
    client = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    with tx() as conn:
        return svc.place_preorder(conn, slug, body, client)
