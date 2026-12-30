"""Proof-of-Demand: she shares a pre-order link before spending on equipment,
and sees how close the orders bring her to paying for it.

All money is Decimal and computed here, never by the LLM. What she "earns" from
an order is the Number Guard contribution per piece (price minus cost per piece)
times the quantity, so the goal tracks money she keeps, not just sales.
"""
import secrets
import string
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from psycopg import Connection

from app.core import crypto
from app.core.errors import ApiError
from app.numberguard.engine import orders_to_unlock

SLUG_ALPHABET = string.ascii_lowercase + string.digits
MAX_PICKUP_DAYS = 60
MAX_ORDERS_PER_PHONE_PER_DAY = 10
MAX_ORDERS_PER_CATALOGUE_PER_DAY = 300
MAX_ORDERS_PER_CLIENT_PER_HOUR = 20   # a family ordering together is fine; a script is not
ZERO = Decimal("0")


# ---------------- pure maths (tested without a database) ----------------
@dataclass
class OrderLine:
    quantity: int
    amount_inr: Decimal
    contribution_per_piece_inr: Decimal | None  # None when the product has no costing
    confirmed: bool = True                      # False while she has not confirmed the order


def progress(all_lines: list[OrderLine], expenses_inr: Decimal, goal: dict | None,
             main_contribution_inr: Decimal | None) -> dict:
    # Only orders she has confirmed count. Anyone can open her page and type a name, so a
    # new order is a promise from a stranger until she has called back and said yes.
    lines = [ln for ln in all_lines if ln.confirmed]
    waiting = [ln for ln in all_lines if not ln.confirmed]
    costed = [ln for ln in lines if ln.contribution_per_piece_inr is not None]
    earned = sum((ln.contribution_per_piece_inr * ln.quantity for ln in costed), ZERO) if costed else None
    out = {
        "orders": len(lines),
        "pieces": sum(ln.quantity for ln in lines),
        "sales_inr": sum((ln.amount_inr for ln in lines), ZERO),
        "expenses_inr": expenses_inr,
        "earned_inr": earned,
        "uncosted_orders": len(lines) - len(costed),
        "waiting_orders": len(waiting),
        "waiting_pieces": sum(ln.quantity for ln in waiting),
        "goal": goal,
        "goal_pct": None,
        "pieces_to_goal": None,
        "unlocked": False,
    }
    if goal is None:
        return out
    cost = Decimal(goal["cost_inr"])
    have = earned if earned is not None and earned > 0 else ZERO
    out["unlocked"] = have >= cost
    out["goal_pct"] = min(int(have * 100 / cost), 100)
    if out["unlocked"]:
        out["pieces_to_goal"] = 0
    elif main_contribution_inr is not None:
        # Same rule as Number Guard's "buy the steamer after N orders"; None if each piece loses money.
        out["pieces_to_goal"] = orders_to_unlock(cost - have, main_contribution_inr)
    return out


# ---------------- products and catalogue ----------------
def _product_row(r: dict) -> dict:
    return {
        "id": r["id"], "name": r["name_en"], "price_inr": r["price_inr"], "description": r["description_en"],
        "is_available": r["is_available"], "has_costing": r["latest_calculation_id"] is not None,
    }


def list_products(conn: Connection, user_id: UUID) -> list[dict]:
    rows = conn.execute("SELECT * FROM products WHERE user_id = %s ORDER BY created_at", (user_id,)).fetchall()
    return [_product_row(r) for r in rows]


def save_product(conn: Connection, user_id: UUID, p, product_id: UUID | None = None) -> dict:
    # The name is stored as she typed it, in name_en (the column Number Guard also uses).
    if product_id is None:
        row = conn.execute(
            """INSERT INTO products (user_id, name_en, price_inr, description_en, is_available)
               VALUES (%s, %s, %s, %s, %s) RETURNING *""",
            (user_id, p.name.strip(), p.price_inr, p.description, p.is_available),
        ).fetchone()
    else:
        row = conn.execute(
            """UPDATE products SET name_en = %s, price_inr = %s, description_en = %s, is_available = %s
                WHERE id = %s AND user_id = %s RETURNING *""",
            (p.name.strip(), p.price_inr, p.description, p.is_available, product_id, user_id),
        ).fetchone()
        if not row:
            raise ApiError(404, "NOT_FOUND", "Product not found")
    return _product_row(row)


def get_catalogue(conn: Connection, user_id: UUID) -> dict:
    cat = conn.execute("SELECT * FROM catalogues WHERE user_id = %s", (user_id,)).fetchone()
    return {
        "slug": cat["slug"] if cat else None,
        "title": cat["title"] if cat else None,
        "is_published": bool(cat and cat["is_published"]),
        "products": list_products(conn, user_id),
    }


def publish(conn: Connection, user_id: UUID, title: str) -> dict:
    available = conn.execute(
        "SELECT count(*) AS n FROM products WHERE user_id = %s AND is_available AND price_inr IS NOT NULL", (user_id,)
    ).fetchone()["n"]
    if not available:
        raise ApiError(409, "NO_PRODUCTS", "Add at least one product with a price first")
    # 8 random characters: about 2.8 trillion options, so links cannot be guessed in practice.
    slug = "".join(secrets.choice(SLUG_ALPHABET) for _ in range(8))
    conn.execute(
        """INSERT INTO catalogues (user_id, slug, title, is_published, published_at) VALUES (%s, %s, %s, true, now())
           ON CONFLICT (user_id) DO UPDATE SET title = EXCLUDED.title, is_published = true,
               published_at = COALESCE(catalogues.published_at, now())""",
        (user_id, slug, title.strip()),
    )
    return get_catalogue(conn, user_id)


def unpublish(conn: Connection, user_id: UUID) -> dict:
    conn.execute("UPDATE catalogues SET is_published = false WHERE user_id = %s", (user_id,))
    return get_catalogue(conn, user_id)


# ---------------- public page ----------------
def _published(conn: Connection, slug: str) -> dict:
    cat = conn.execute(
        """SELECT c.*, u.preferred_lang, bp.display_name, bp.district
             FROM catalogues c JOIN users u ON u.id = c.user_id
             LEFT JOIN business_profiles bp ON bp.user_id = c.user_id
            WHERE c.slug = %s AND c.is_published""",
        (slug,),
    ).fetchone()
    if not cat:
        raise ApiError(404, "NOT_FOUND", "This page is not available")
    return cat


def public_catalogue(conn: Connection, slug: str) -> dict:
    cat = _published(conn, slug)
    rows = conn.execute(
        """SELECT id, name_en, price_inr, description_en FROM products
            WHERE user_id = %s AND is_available AND price_inr IS NOT NULL ORDER BY created_at""",
        (cat["user_id"],),
    ).fetchall()
    return {
        "title": cat["title"], "seller": cat["display_name"], "district": cat["district"],
        "lang": cat["preferred_lang"],
        "products": [{"id": r["id"], "name": r["name_en"], "price_inr": r["price_inr"],
                      "description": r["description_en"]} for r in rows],
    }


def place_preorder(conn: Connection, slug: str, o, client: str = "", today: date | None = None) -> dict:
    """A customer's pre-order from the public page. No login, so every limit is here."""
    today = today or date.today()
    cat = _published(conn, slug)
    if not (today <= o.pickup_date <= today + timedelta(days=MAX_PICKUP_DAYS)):
        raise ApiError(422, "BAD_DATE", "Pick a date in the next 60 days", {"pickup_date": "out of range"})
    product = conn.execute(
        """SELECT id, name_en, price_inr FROM products
            WHERE id = %s AND user_id = %s AND is_available AND price_inr IS NOT NULL""",
        (o.product_id, cat["user_id"]),
    ).fetchone()
    if not product:
        raise ApiError(404, "NOT_FOUND", "This item is no longer available")
    amount = product["price_inr"] * o.quantity
    receipt = {"product": product["name_en"], "quantity": o.quantity, "amount_inr": amount, "pickup_date": o.pickup_date}

    # A bot filled the hidden field: answer as if it worked, store nothing.
    if o.website:
        return {**receipt, "ref": _ref()}

    phone_h = crypto.keyed_hash("customer-phone", o.customer_phone)
    client_h = crypto.keyed_hash("client", client) if client else None

    # A second tap on a slow phone: same number, item, quantity and day within 10 minutes
    # returns the first order instead of making a copy in her inbox.
    same = conn.execute(
        """SELECT ref FROM preorders
            WHERE catalogue_id = %s AND customer_phone_hash = %s AND product_id = %s AND quantity = %s
              AND pickup_date = %s AND created_at > now() - interval '10 minutes'
            ORDER BY created_at DESC LIMIT 1""",
        (cat["id"], phone_h, product["id"], o.quantity, o.pickup_date),
    ).fetchone()
    if same:
        return {**receipt, "ref": same["ref"]}

    # Limits, so a stranger with the link cannot flood her inbox.
    counts = conn.execute(
        """SELECT count(*) AS all_day,
                  count(*) FILTER (WHERE customer_phone_hash = %s) AS phone_day,
                  count(*) FILTER (WHERE client_hash = %s AND created_at > now() - interval '1 hour') AS client_hour
             FROM preorders WHERE catalogue_id = %s AND created_at > now() - interval '1 day'""",
        (phone_h, client_h, cat["id"]),
    ).fetchone()
    if counts["all_day"] >= MAX_ORDERS_PER_CATALOGUE_PER_DAY:
        raise ApiError(429, "TOO_MANY", "Too many orders today. Please contact the seller directly.")
    if counts["phone_day"] >= MAX_ORDERS_PER_PHONE_PER_DAY:
        raise ApiError(429, "TOO_MANY_PHONE", "Too many orders from this number today.")
    if client_h and counts["client_hour"] >= MAX_ORDERS_PER_CLIENT_PER_HOUR:
        raise ApiError(429, "TOO_MANY", "Too many orders from this device. Please try again later.")

    ref = _ref()
    conn.execute(
        """INSERT INTO preorders (catalogue_id, product_id, customer_name, customer_phone_enc, customer_phone_hash,
                                  client_hash, ref, quantity, pickup_date, note, amount_inr)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (cat["id"], product["id"], o.customer_name, crypto.encrypt(o.customer_phone), phone_h, client_h, ref,
         o.quantity, o.pickup_date, o.note or None, amount),
    )
    return {**receipt, "ref": ref}


def _ref() -> str:
    # 6 characters without look-alikes (no 0/o, 1/l/i), easy to read out on a call.
    return "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(6)).upper()


# ---------------- her orders, expenses, goal ----------------
def list_orders(conn: Connection, user_id: UUID) -> list[dict]:
    rows = conn.execute(
        """SELECT o.*, p.name_en FROM preorders o
             JOIN catalogues c ON c.id = o.catalogue_id JOIN products p ON p.id = o.product_id
            WHERE c.user_id = %s ORDER BY o.created_at DESC LIMIT 200""",
        (user_id,),
    ).fetchall()
    return [{
        "id": r["id"], "ref": r["ref"], "product": r["name_en"], "quantity": r["quantity"], "amount_inr": r["amount_inr"],
        "customer_name": r["customer_name"], "customer_phone": crypto.decrypt(bytes(r["customer_phone_enc"])),
        "pickup_date": r["pickup_date"], "note": r["note"], "status": r["status"],
        "created_at": r["created_at"].isoformat(),
    } for r in rows]


def set_order_status(conn: Connection, user_id: UUID, order_id: UUID, status: str) -> None:
    row = conn.execute(
        """UPDATE preorders o SET status = %s FROM catalogues c
            WHERE o.id = %s AND c.id = o.catalogue_id AND c.user_id = %s RETURNING o.id""",
        (status, order_id, user_id),
    ).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Order not found")


def list_expenses(conn: Connection, user_id: UUID) -> list[dict]:
    return conn.execute(
        """SELECT id, spent_on, category, amount_inr, note FROM expenses
            WHERE user_id = %s ORDER BY spent_on DESC, created_at DESC LIMIT 200""",
        (user_id,),
    ).fetchall()


def add_expense(conn: Connection, user_id: UUID, e) -> dict:
    return conn.execute(
        """INSERT INTO expenses (user_id, spent_on, category, amount_inr, note) VALUES (%s, %s, %s, %s, %s)
           RETURNING id, spent_on, category, amount_inr, note""",
        (user_id, e.spent_on, e.category, e.amount_inr, (e.note or "").strip() or None),
    ).fetchone()


def delete_expense(conn: Connection, user_id: UUID, expense_id: UUID) -> None:
    if not conn.execute("DELETE FROM expenses WHERE id = %s AND user_id = %s RETURNING id", (expense_id, user_id)).fetchone():
        raise ApiError(404, "NOT_FOUND", "Expense not found")


def set_goal(conn: Connection, user_id: UUID, g) -> None:
    conn.execute(
        """INSERT INTO goals (user_id, label, cost_inr) VALUES (%s, %s, %s)
           ON CONFLICT (user_id) DO UPDATE SET label = EXCLUDED.label, cost_inr = EXCLUDED.cost_inr, updated_at = now()""",
        (user_id, g.label.strip(), g.cost_inr),
    )


def get_progress(conn: Connection, user_id: UUID) -> dict:
    rows = conn.execute(
        """SELECT o.quantity, o.amount_inr, o.status,
                  (calc.outputs->>'contribution_per_piece_inr')::numeric AS contribution
             FROM preorders o
             JOIN catalogues c ON c.id = o.catalogue_id
             JOIN products p ON p.id = o.product_id
             LEFT JOIN calculations calc ON calc.id = p.latest_calculation_id
            WHERE c.user_id = %s AND o.status <> 'cancelled' AND NOT o.is_test""",
        (user_id,),
    ).fetchall()
    lines = [OrderLine(r["quantity"], r["amount_inr"], r["contribution"], r["status"] != "new") for r in rows]
    expenses = conn.execute(
        "SELECT COALESCE(sum(amount_inr), 0) AS s FROM expenses WHERE user_id = %s", (user_id,)
    ).fetchone()["s"]
    goal = conn.execute("SELECT label, cost_inr FROM goals WHERE user_id = %s", (user_id,)).fetchone()
    # Her main product: the one she costed most recently.
    main = conn.execute(
        """SELECT (calc.outputs->>'contribution_per_piece_inr')::numeric AS contribution
             FROM products p JOIN calculations calc ON calc.id = p.latest_calculation_id
            WHERE p.user_id = %s ORDER BY calc.created_at DESC LIMIT 1""",
        (user_id,),
    ).fetchone()
    out = progress(lines, expenses, dict(goal) if goal else None, main["contribution"] if main else None)
    # What she has done so far, so Home can show one "do this next" step.
    done = conn.execute(
        """SELECT EXISTS (SELECT 1 FROM products WHERE user_id = %(u)s AND latest_calculation_id IS NOT NULL) AS has_costing,
                  EXISTS (SELECT 1 FROM catalogues WHERE user_id = %(u)s AND is_published) AS published""",
        {"u": user_id},
    ).fetchone()
    out["has_costing"], out["published"] = done["has_costing"], done["published"]
    return out
