import pytest

from app.services.profile_rules import rule_based_extract


@pytest.mark.parametrize("text,monthly,yearly", [
    # Week and year in separate sentences: the 50 must not be read as yearly sales.
    ("मी घरी उकडीचे मोदक बनवते. आठवड्याला 50 मोदक विकेन. वर्षाला 60000 रुपये विक्री होईल.", 200, 60000),
    ("I can sell about 50 modak a week. About 60000 a year.", 200, 60000),
    ("महीने में 200 पीस, साल में 1.5 लाख", 200, 150000),
    ("वर्षाला 1,50,000 विक्री", None, 150000),
    ("I sell 200 pieces a month", 200, None),
])
def test_quantities_are_read_per_sentence(text, monthly, yearly):
    out = rule_based_extract(text)
    assert out["expected_monthly_units"] == monthly
    assert out["expected_annual_turnover_inr"] == yearly


def test_cost_reader_review_cases_f_and_g():
    from app.services.costing_rules import rule_based_costing_extract as read
    d = read("Rope 200, beads 50, I make 2 hangings from it, sell one for 450, 10 a month")
    assert [i["name"] for i in d["ingredients"]] == ["Rope", "beads"] and d["pieces_per_batch"] == 2
    assert read("I buy each saree for 500, sell it for 700, 40 a month")["ingredients"][0]["name"] == "saree"
    d = read("क्रीम 400 की आती है, 20 ग्राहकों के लिए चलती है, एक ग्राहक से 250 लेती हूँ, महीने में 30 ग्राहक", service=True)
    assert d["ingredients"][0]["name"] == "क्रीम" and d["pieces_per_batch"] == 20
    assert d["price_per_piece_inr"] == "250" and d["monthly_volume"] == 30


def test_explanation_leaves_out_empty_one_time_and_speaks_of_customers():
    from app.services.explain_text import explain
    vals = {"variable_cost_per_piece": "₹20", "contribution_per_piece": "₹230", "margin_pct": "92%",
            "one_time_total": "₹0", "breakeven_units": "0", "cash_needed": "₹800"}
    text = explain("en", [], vals, service=True, has_one_time=False)
    assert "customer" in text and "one-time" not in text and "piece" not in text


def test_one_for_n_without_a_sell_word_is_the_price():
    from app.services.costing_rules import rule_based_costing_extract as read
    assert read("मेण 200, एक मेणबत्ती 40 ला, महिन्याला 150")["price_per_piece_inr"] == "40"
    assert read("एक मोमबत्ती 40 में")["price_per_piece_inr"] == "40"
    assert read("one for 25")["price_per_piece_inr"] == "25"
    flour = read("एक किलो पीठ 60")
    assert "price_per_piece_inr" not in flour and flour["ingredients"][0]["amount_inr"] == "60"


def test_pieces_from_one_lot_is_the_lot_size():
    from app.services.costing_rules import rule_based_costing_extract as f
    d = f("Material 300, gas 20, 25 pieces from one lot, packing 4, I sell one for 30, 100 a month")
    assert d["pieces_per_batch"] == 25 and d["price_per_piece_inr"] == "30"
    assert d["ingredients"] == [{"name": "Material", "amount_inr": "300"}]
