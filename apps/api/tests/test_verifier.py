from app.services.verifier import fill_placeholders


def test_placeholders_filled_and_stray_digits_rejected():
    vals = {"cash_needed": "₹2,404"}
    text, r = fill_placeholders("Keep {{cash_needed}} ready.", vals)
    assert r.ok and text == "Keep ₹2,404 ready."
    _, r = fill_placeholders("Keep {{cash_needed}} ready, about 2500.", vals)
    assert not r.ok and "llm_wrote_a_digit" in r.reasons
    _, r = fill_placeholders("Profit {{profit_made_up}}.", vals)
    assert not r.ok
