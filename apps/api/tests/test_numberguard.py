from decimal import Decimal as D

from app.numberguard import compute, orders_to_unlock
from app.numberguard.models import CostingInput, CostLine


def sunita(**kw):
    base = dict(
        ingredients=[CostLine(name="rice flour", amount_inr=D("60")), CostLine(name="coconut + jaggery", amount_inr=D("180"))],
        fuel_per_batch_inr=D("20"),
        pieces_per_batch=21,
        packaging_per_piece_inr=D("2"),
        one_time_costs=[CostLine(name="steamer", amount_inr=D("1800"))],
        price_per_piece_inr=D("25"),
        monthly_volume=200,
    )
    base.update(kw)
    return CostingInput(**base)


def test_sunita_numbers_are_exact():
    r = compute(sunita())
    # (60+180+20)/21 + 2 = 14.380952... -> 14.38
    assert r.variable_cost_per_piece_inr == D("14.38")
    assert r.contribution_per_piece_inr == D("10.62")
    assert r.margin_pct == D("42.5")
    # ceil(1800 / 10.619...) = 170
    assert r.breakeven_units == 170
    # 10.619... * 200 = 2123.81
    assert r.monthly_profit_inr == D("2123.81")
    # 1800 + 2 batches * 260 + 2*21*2 packaging = 2404
    assert r.cash_needed_inr == D("2404.00")
    assert r.warnings == []


def test_loss_making_price_has_no_breakeven():
    r = compute(sunita(price_per_piece_inr=D("10")))
    assert r.breakeven_units is None
    assert "price_below_cost" in r.warnings


def test_scenarios_are_fixed_and_worse():
    r = compute(sunita())
    keys = [s.key for s in r.scenarios]
    assert keys == ["price_minus_10", "ingredients_plus_15", "volume_minus_30"]
    assert all(s.monthly_profit_inr < r.monthly_profit_inr for s in r.scenarios)


def test_unlock():
    assert orders_to_unlock(D("1800"), D("10.62")) == 170
    assert orders_to_unlock(D("1800"), D("0")) is None


def test_placeholders_are_formatted_in_code():
    p = compute(sunita()).placeholders()
    assert p["cash_needed"] == "₹2,404"
    assert p["margin_pct"] == "42.5%"


def test_negative_money_is_formatted_with_sign_before_rupee():
    from app.services.indian_numbers import format_inr_plain

    assert format_inr_plain(D("-2.38")) == "-₹2.38"


def test_her_time_has_a_price():
    # 200 pieces / 21 per batch = 9.52 batches; x 2.5 h = 23.8 h a month.
    # Monthly profit 200 x 10.619... = 2123.81; / 23.8095 h = 89.20 per hour.
    r = compute(sunita(hours_per_batch=D("2.5")))
    assert r.hours_per_month == D("23.8")
    assert r.earning_per_hour_inr == D("89.20")
    assert r.placeholders()["earning_per_hour"] == "₹89.20"


def test_no_hours_means_no_hourly_figure():
    assert compute(sunita()).earning_per_hour_inr is None
    assert compute(sunita(hours_per_batch=D("2"), monthly_volume=0)).earning_per_hour_inr is None


def test_costs_said_in_three_languages():
    from app.services.costing_rules import rule_based_costing_extract as f
    said = {
        "mr": "तांदळाचे पीठ 60 रुपये, नारळ आणि गूळ 180, गॅस 20, एका घाण्यात 21 मोदक, पॅकिंग 2 रुपये, "
              "मोदक पात्र 1800, एक मोदक 25 ला विकते, महिन्याला 200, एका घाण्याला 2.5 तास",
        "en": "Rice flour 60 rupees, coconut and jaggery 180. Gas 20 per batch. 21 modak in one batch. Packing 2 rupees. "
              "Steamer 1800 one time. I sell each for 25. About 200 a month. 2.5 hours per batch.",
        "hi": "चावल का आटा 60 रुपये, नारियल गुड़ 180, गैस 20 और पैकिंग 2 रुपये, एक बार में 21 मोदक, बर्तन 1800, "
              "एक मोदक 25 में बेचती हूँ, महीने में 200, एक बैच में 2.5 घंटे",
    }
    for lang, text in said.items():
        d = f(text)
        assert [i["amount_inr"] for i in d["ingredients"]] == ["60", "180"], lang
        assert d["one_time_costs"][0]["amount_inr"] == "1800", lang
        assert (d["fuel_per_batch_inr"], d["pieces_per_batch"], d["packaging_per_piece_inr"]) == ("20", 21, "2"), lang
        assert (d["price_per_piece_inr"], d["monthly_volume"], d["hours_per_batch"]) == ("25", 200, "2.5"), lang
    assert f("चावल का आटा 60")["ingredients"][0]["name"] == "चावल का आटा"   # "चा" inside a word is kept


def test_spoken_number_words():
    from app.services.costing_rules import rule_based_costing_extract as f
    d = f("तांदळाचे पीठ साठ रुपये, एक मोदक 25 ला विकते, एका घाण्याला अडीच तास")
    assert d["ingredients"][0]["amount_inr"] == "60" and d["price_per_piece_inr"] == "25" and d["hours_per_batch"] == "2.5"


def test_model_cost_values_must_be_her_own_words():
    # Live biscuit test: the model put her selling price into packing and made up
    # "2 a month" and "2 hours". Those are dropped; names she said are kept in her words.
    from app.services.costing import grounded
    from app.services.costing_rules import rule_based_costing_extract as f
    t = "मैदा 80 रुपये, साखर 40, तूप 150, एका वेळी एक किलो बिस्किटे होतात, अर्ध्या किलोचे पाकीट 200 ला विकते"
    model = {"ingredients": [{"name": "मैदा", "amount_inr": "80"}, {"name": "sugar", "amount_inr": "40"}],
             "one_time_costs": [], "packaging_per_piece_inr": "200", "price_per_piece_inr": "200", "monthly_volume": 2, "hours_per_batch": "2"}
    g = grounded(model, t, f(t))
    assert g["price_per_piece_inr"] == "200" and g["packaging_per_piece_inr"] is None
    assert g["monthly_volume"] is None and g["hours_per_batch"] is None
    assert [i["name"] for i in g["ingredients"]] == ["मैदा", "साखर"]
