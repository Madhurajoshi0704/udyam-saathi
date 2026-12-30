"""Proof-of-Demand: the goal maths (no DB) and the full pre-order loop (needs Postgres)."""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.services.sell import OrderLine, progress
from tests.test_api_flow import _db_ok

D = Decimal


def test_progress_counts_what_she_keeps_not_sales():
    lines = [OrderLine(10, D("250"), D("10.62")), OrderLine(4, D("100"), D("10.62"))]
    p = progress(lines, D("300"), {"label": "steamer", "cost_inr": D("1800")}, D("10.62"))
    assert p["orders"] == 2 and p["pieces"] == 14 and p["sales_inr"] == D("350")
    assert p["earned_inr"] == D("148.68")              # 14 x 10.62
    assert p["goal_pct"] == 8 and not p["unlocked"]
    assert p["pieces_to_goal"] == 156                  # ceil((1800 - 148.68) / 10.62)


def test_goal_unlocks_and_uncosted_orders_are_flagged():
    lines = [OrderLine(200, D("5000"), D("10")), OrderLine(5, D("100"), None)]
    p = progress(lines, D("0"), {"label": "oven", "cost_inr": D("1500")}, D("10"))
    assert p["unlocked"] and p["goal_pct"] == 100 and p["pieces_to_goal"] == 0
    assert p["uncosted_orders"] == 1


def test_unconfirmed_orders_do_not_count():
    # A stranger's order for 200 pieces must not pay for the oven until she confirms it.
    lines = [OrderLine(200, D("5000"), D("10"), confirmed=False), OrderLine(4, D("100"), D("10"))]
    p = progress(lines, D("0"), {"label": "oven", "cost_inr": D("1500")}, D("10"))
    assert p["orders"] == 1 and p["pieces"] == 4 and p["earned_inr"] == D("40")
    assert not p["unlocked"] and p["waiting_orders"] == 1 and p["waiting_pieces"] == 200


def test_no_costing_means_no_promise():
    p = progress([OrderLine(3, D("75"), None)], D("0"), {"label": "oven", "cost_inr": D("1500")}, None)
    assert p["earned_inr"] is None and p["pieces_to_goal"] is None and p["goal_pct"] == 0


def test_losing_product_never_unlocks():
    p = progress([], D("0"), {"label": "oven", "cost_inr": D("1500")}, D("-2.38"))
    assert p["pieces_to_goal"] is None and not p["unlocked"]


needs_db = pytest.mark.skipif(not _db_ok(), reason="Postgres not reachable or ledger not loaded")


@needs_db
def test_preorder_loop(client, auth):
    _, h = auth
    v = "/api/v1"
    costing = {"product_name": "modak", "lang": "en", "inputs": {
        "ingredients": [{"name": "rice flour", "amount_inr": "60"}, {"name": "coconut + jaggery", "amount_inr": "180"}],
        "fuel_per_batch_inr": "20", "pieces_per_batch": 21, "packaging_per_piece_inr": "2",
        "one_time_costs": [{"name": "steamer", "amount_inr": "1800"}], "price_per_piece_inr": "25", "monthly_volume": 200}}
    assert client.post(f"{v}/costing", json=costing, headers=h).status_code == 200
    assert client.post(f"{v}/catalogue/publish", json={"title": "Sunita's modak"}, headers=h).status_code == 200
    cat = client.get(f"{v}/catalogue", headers=h).json()
    slug, product = cat["slug"], cat["products"][0]
    assert cat["is_published"] and product["has_costing"]

    page = client.get(f"{v}/public/c/{slug}").json()
    assert page["products"][0]["price_inr"] == "25.00"
    order = {"product_id": product["id"], "quantity": 21, "customer_name": "Asha", "customer_phone": "9822000001",
             "pickup_date": str(date.today() + timedelta(days=3))}
    r = client.post(f"{v}/public/c/{slug}/preorders", json=order)
    assert r.status_code == 201 and r.json()["amount_inr"] == "525.00"   # price set by the server, not the client
    bad = client.post(f"{v}/public/c/{slug}/preorders", json={**order, "pickup_date": str(date.today() - timedelta(days=1))})
    assert bad.status_code == 422

    inbox = client.get(f"{v}/orders", headers=h).json()
    assert inbox[0]["customer_phone"] == "9822000001" and inbox[0]["status"] == "new"
    client.post(f"{v}/expenses", json={"spent_on": str(date.today()), "category": "ingredients", "amount_inr": "240"}, headers=h)
    p = client.put(f"{v}/goal", json={"label": "steamer", "cost_inr": "1800"}, headers=h).json()
    assert p["orders"] == 0 and p["waiting_orders"] == 1 and p["goal_pct"] == 0   # not confirmed yet
    client.put(f"{v}/orders/{inbox[0]['id']}/status", json={"status": "confirmed"}, headers=h)
    p = client.get(f"{v}/progress", headers=h).json()
    assert p["earned_inr"] == "223.02" and p["pieces_to_goal"] == 149 and p["expenses_inr"] == "240.00"

    client.put(f"{v}/orders/{inbox[0]['id']}/status", json={"status": "cancelled"}, headers=h)
    assert client.get(f"{v}/progress", headers=h).json()["orders"] == 0
    client.post(f"{v}/catalogue/unpublish", headers=h)
    assert client.get(f"{v}/public/c/{slug}").status_code == 404


@needs_db
def test_costs_said_become_a_draft_and_bad_values_are_dropped(client, auth):
    _, h = auth
    d = client.post("/api/v1/costing/extract", json={"text": "गॅस 20, एका घाण्यात 0 मोदक, एक मोदक 25 ला विकते, एका घाण्याला 2 तास", "lang": "mr"}, headers=h).json()
    assert d["fuel_per_batch_inr"] == "20" and d["price_per_piece_inr"] == "25" and d["hours_per_batch"] == "2"
    assert "pieces_per_batch" not in d    # 0 pieces fails the same check the calculation uses


@needs_db
def test_network_ranks_her_district_first_and_examples_cannot_be_sent(client, auth):
    _, h = auth
    e = client.post("/api/v1/profile/extract", json={"text": "मी कोल्हापूरची आहे. मी घरी उकडीचे मोदक बनवते.", "lang": "mr"}, headers=h).json()
    client.put("/api/v1/profile?lang=mr&confirm=true", json={**e["profile_draft"], "self_fund_inr": "5000", "age_years": 34}, headers=h)
    d = client.get("/api/v1/network?lang=mr", headers=h).json()
    assert d["offices"] and all(p["is_demo"] for p in d["people"])
    top = d["people"][0]
    assert top["district"] == "कोल्हापूर" and "same_district" in top["match"]
    i = client.post(f"/api/v1/network/{top['id']}/intro", json={"ask": "pricing", "lang": "mr"}, headers=h).json()
    assert "कोल्हापूर" in i["text"] and i["can_send"] is False


@needs_db
def test_public_page_survives_double_taps_bots_and_floods(client, auth):
    _, h = auth
    v = "/api/v1"
    client.post(f"{v}/products", json={"name": "ladoo", "price_inr": "10", "is_available": True}, headers=h)
    slug = client.post(f"{v}/catalogue/publish", json={"title": "Test"}, headers=h).json()["slug"]
    pid = client.get(f"{v}/public/c/{slug}").json()["products"][0]["id"]
    order = {"product_id": pid, "quantity": 2, "customer_name": "Asha\u200b\u0007", "customer_phone": "9822000002",
             "pickup_date": str(date.today() + timedelta(days=2))}

    first = client.post(f"{v}/public/c/{slug}/preorders", json=order).json()
    again = client.post(f"{v}/public/c/{slug}/preorders", json=order).json()
    assert first["ref"] == again["ref"] and len(first["ref"]) == 6          # double tap: one order
    bot = client.post(f"{v}/public/c/{slug}/preorders", json={**order, "quantity": 3, "website": "x"})
    assert bot.status_code == 201                                            # bot sees success...
    inbox = client.get(f"{v}/orders", headers=h).json()
    assert len(inbox) == 1 and inbox[0]["customer_name"] == "Asha"           # ...but nothing is stored

    hdr = {"x-forwarded-for": "203.0.113.9"}
    codes = [client.post(f"{v}/public/c/{slug}/preorders", headers=hdr,
                         json={**order, "quantity": 1, "customer_phone": f"98220{n:05d}"}).status_code for n in range(21)]
    assert codes[:20] == [201] * 20 and codes[20] == 429                     # one device, 20 an hour
