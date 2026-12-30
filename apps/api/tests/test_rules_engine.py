from pathlib import Path

import yaml

from app.ledger.ingest import load_files
from app.services.rules_engine import build_context, evaluate_record

RECORDS = Path(__file__).resolve().parents[3] / "data" / "ledger" / "records"


def rec(key, version=None):
    for r in load_files(RECORDS):
        if r.record_key == key and (version is None or r.version == version):
            return r.model_dump()
    raise KeyError(key)


SUNITA = {"sector": "home_food", "state": "MH", "district": "Kolhapur", "channels": ["whatsapp"],
          "expected_annual_turnover_inr": 60000, "self_fund_inr": 5000}


def test_all_yaml_records_validate():
    assert len(load_files(RECORDS)) >= 10


def test_fssai_registration_for_small_turnover_uses_new_limit():
    item = evaluate_record(rec("fssai.registration.turnover_threshold", 2), build_context(SUNITA), "en")
    assert item["status"] == "required"
    assert "₹1.5 crore" in item["reason"] and "Registration" in item["reason"]


def test_fssai_between_old_and_new_limit_is_registration_not_licence():
    # ₹20 lakh: the OLD rule would say licence. The current record says registration.
    item = evaluate_record(rec("fssai.registration.turnover_threshold", 2),
                           build_context({**SUNITA, "expected_annual_turnover_inr": 2000000}), "en")
    assert "Registration" in item["reason"] and "Licence" not in item["reason"]


def test_unknown_turnover_still_says_fssai_is_needed_and_asks_for_sales():
    # Every food business needs FSSAI; sales only decide registration or licence. A missing
    # sales figure must not hide FSSAI from her plan (first-time user test, 22 Dec).
    item = evaluate_record(rec("fssai.registration.turnover_threshold", 2),
                           build_context({k: v for k, v in SUNITA.items() if k != "expected_annual_turnover_inr"}), "en")
    assert item["status"] == "required" and "Tell us your expected yearly sales" in item["reason"]


def test_gst_not_needed_below_threshold_and_ecommerce_is_flagged():
    gst = rec("gst.registration.goods_threshold")
    assert evaluate_record(gst, build_context(SUNITA), "en")["status"] == "not_needed"
    assert evaluate_record(gst, build_context({**SUNITA, "channels": ["ecommerce"]}), "en")["status"] == "unknown"


def test_mudra_says_no_loan_needed_when_self_funded():
    ctx = build_context(SUNITA, {"cash_needed_inr": "2404.00"})
    assert evaluate_record(rec("scheme.pmmy"), ctx, "en")["status"] == "not_needed_yet"
    ctx = build_context({**SUNITA, "self_fund_inr": 0}, {"cash_needed_inr": "40000"})
    item = evaluate_record(rec("scheme.pmmy"), ctx, "en")
    assert item["status"] == "possible" and "Shishu" in item["reason"]


def test_cmegp_has_a_minimum_age_and_no_upper_limit():
    # The old limit (45, plus 5 years for women) is gone from the DIC Kolhapur manual, Nov 2026.
    cm = rec("scheme.cmegp")
    base = {**SUNITA, "self_fund_inr": 0}
    calc = {"cash_needed_inr": "300000"}
    assert evaluate_record(cm, build_context({**base, "age_years": 48}, calc), "en")["status"] == "not_yet"
    assert evaluate_record(cm, build_context({**base, "age_years": 58}, calc), "en")["status"] == "not_yet"
    assert evaluate_record(cm, build_context({**base, "age_years": 17}, calc), "en")["status"] == "not_suitable"


def test_yearly_sales_worked_out_from_numbers_but_hers_wins():
    from app.services.rules_engine import build_context
    calc = {"cash_needed_inr": "4000", "inputs": {"price_per_piece_inr": "200", "monthly_volume": 20}}
    ctx = build_context({"sector": "home_food"}, calc)
    assert ctx["expected_annual_turnover_inr"] == 48000 and ctx["turnover_estimated"]
    assert ctx["expected_monthly_units"] == 20
    ctx = build_context({"sector": "home_food", "expected_annual_turnover_inr": 90000}, calc)
    assert ctx["expected_annual_turnover_inr"] == 90000 and "turnover_estimated" not in ctx
