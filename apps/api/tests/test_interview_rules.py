"""Loan interview practice, the parts that need no database: reading answers, checking the
model's follow-up question, and choosing feedback from her figures."""
import string
from decimal import Decimal as D

import pytest

from app.services import interview as iv
from app.services import interview_text as T
from app.services.interview_rules import numbers_said, rule_based_interview

FIGURES = {
    "own": D("5000"), "orders": 25, "pieces": 60, "sales": D("1500"), "waiting": 0, "has_expenses": True, "goal": None,
    "pieces_to_goal": None, "has_costing": True, "cost": D("14.38"), "keep": D("10.62"), "price": D("25"), "cash": D("20000"),
    "slow": D("1486.80"), "volume": 200, "loss": False, "gap": D("15000"),
}
EMPTY = {**FIGURES, "own": None, "orders": 0, "pieces": 0, "sales": D("0"), "has_expenses": False, "has_costing": False, "cost": None,
         "keep": None, "price": None, "cash": None, "slow": None, "volume": None, "gap": None}


def read(**kw):
    return {"covered": [], "amount": None, "no_loan": False, "asked_officer": False, **kw}


@pytest.mark.parametrize("said, amount", [
    ("मला 50,000 रुपये हवे आहेत, स्टीमरसाठी", 50000), ("मला पन्नास हजार रुपये हवेत.", 50000), ("मला पंचवीस हजार, मशीनसाठी", 25000),
    ("एक लाख रुपये", 100000), ("दीड लाख हवेत", 150000), ("मुझे पचास हज़ार चाहिए", 50000), ("५०००० रुपये", 50000),
    ("I need fifty thousand rupees for a steamer", 50000), ("Rs 50,000, for an oven", 50000), ("one lakh", 100000),
])
def test_amounts_in_her_words(said, amount):
    assert numbers_said(said) == [D(amount)]
    assert rule_based_interview("loan", ["amount", "use"], said)["amount_inr"] == str(D(amount).normalize())


def test_model_amount_counts_only_if_she_said_it():
    made_up = iv.read_result("loan", {"covered": ["amount"], "amount_inr": "75000"}, "I need 50000 for a steamer")
    assert made_up["amount"] == 50000
    chosen = iv.read_result("loan", {"covered": ["amount"], "amount_inr": "20,000"}, "I earn 30000 a month and need 20000")
    assert chosen["amount"] == 20000


def test_many_is_not_a_number():
    assert iv.read_result("demand", {"covered": ["count"]}, "खूप लोक घेतात")["covered"] == []
    assert iv.read_result("demand", {"covered": []}, "महिन्याला पंधरा")["covered"] == ["count"]


def test_customers_she_named_are_not_reported_missing():
    said = "मी घरी मेणबत्त्या बनवते, आणि सोसायटीतल्या बायका दिवाळीला घेतात"
    assert iv.read_result("business", {"covered": ["what"]}, said)["covered"] == ["what", "who"]


@pytest.mark.parametrize("data", [{}, {"covered": None}, {"covered": "amount"}, {"covered": ["approved", 3]}, {"amount_inr": "NaN"}, {"amount_inr": "lots"}])
def test_broken_model_output_is_harmless(data):
    out = iv.read_result("loan", data, "please help me")
    assert out["covered"] == [] and out["amount"] is None and out["no_loan"] is False


@pytest.mark.parametrize("lang, text, ok", [
    ("en", "Why do you want a steamer now?", True),
    ("mr", "तुम्हाला आत्ताच स्टीमर का हवा आहे?", True),
    ("hi", "आप अभी स्टीमर क्यों ख़रीदना चाहती हैं?", True),
    ("mr", "Why do you want a steamer now?", False),             # wrong language
    ("en", "Your loan is approved.", False),                     # not a question
    ("en", "Can you pay 9% interest each month?", False),        # bank terms and a made-up figure
    ("en", "Will you use all 80000 for the steamer?", False),    # not her figure
    ("en", "Will you use all 50000 for the steamer?", True),
    ("en", "Do you have a guarantor for this?", False),
    ("mr", "तुमच्याकडे तारण काय आहे?", False),
    ("en", "Did you apply for the Mudra scheme already?", False),
    ("en", "What exactly will you buy first?", True),
    ("en", "", False),
])
def test_follow_up_is_checked(lang, text, ok):
    assert (iv.clean_follow_up(text, lang, "I need 50000 for a steamer") is not None) is ok


def test_feedback_uses_her_orders():
    out = iv.feedback("demand", read(covered=["count"]), "about 30 a month", FIGURES, "en")
    assert out["good"] and any("25 orders (60 items)" in x and "₹1,500" in x for x in out["next_time"])


@pytest.mark.parametrize("amount, f, tip", [
    (D(50000), FIGURES, "ask_more_than_gap"), (D(5000), FIGURES, "ask_less_than_gap"), (D(15000), FIGURES, None),
    (D(50000), {**FIGURES, "gap": D(0)}, "no_gap"), (D(50000), {**FIGURES, "gap": None, "own": None}, "cash_only"),
    (D(50000), EMPTY, "no_costing_loan"), (D(50000), {**FIGURES, "loss": True}, "loss"),
])
def test_loan_amount_is_compared_with_numbers(amount, f, tip):
    assert iv.fact_tips("loan", read(amount=amount), str(amount), f) == ([tip] if tip else [])


def test_right_figures_need_no_correction():
    assert iv.fact_tips("profit", read(), "it costs 14 and I keep 11", FIGURES) == []
    assert iv.fact_tips("profit", read(), "it costs 5 and I keep 20", FIGURES) == ["say_profit"]


def test_slow_month_with_nothing_left_warns_her():
    assert iv.fact_tips("repay", read(), "", {**FIGURES, "slow": D("-200")}) == ["slow_month_loss"]


@pytest.mark.parametrize("f, no_loan, kind", [
    (FIGURES, False, "gap"), (FIGURES, True, "said_no"), ({**FIGURES, "gap": D(0)}, False, "not_needed"),
    (EMPTY, False, "unknown"), ({**FIGURES, "loss": True}, True, "loss"),
])
def test_verdict(f, no_loan, kind):
    assert iv.verdict(f, no_loan) == kind


def test_every_sentence_exists_in_three_languages_with_the_same_slots():
    def slots(s):
        return {name for _, name, _, _ in string.Formatter().parse(s) if name}

    tables = [T.ASK, T.PROBE, T.GOOD, T.MISSING, T.FACT_TIP, T.VERDICT, T.STRONGER, {"o": T.ORDERS, "o1": T.ORDER_ONE, "g": T.GOAL_NOTE}]
    for table in tables:
        for key, row in table.items():
            assert set(row) == {"en", "mr", "hi"}, key
            assert slots(row["en"]) == slots(row["mr"]) == slots(row["hi"]), key
    for points in T.POINTS.values():
        assert all(p in T.PROBE and p in T.GOOD for p in points)
