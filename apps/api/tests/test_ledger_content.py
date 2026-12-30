"""Checks on the ledger records and the golden set that need no database."""
import re
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from app.ledger.ingest import RECORDS_DIR, load_files
from app.services.ask import MAX_RECORDS
from app.services.indian_numbers import extract_numbers
from app.services.ledger import trust_stamp
from app.services.rules_engine import build_context, evaluate_record

GOLDEN = Path(__file__).resolve().parents[3] / "eval" / "golden_set.yaml"
RECORDS = [r.model_dump() for r in load_files(RECORDS_DIR)]
ACTIVE = {r["record_key"]: r for r in RECORDS if r["status"] != "retired"}
QUESTIONS = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))["questions"]


def test_no_record_claims_a_review_that_did_not_happen():
    for r in RECORDS:
        if r["status"] != "approved":
            assert r["reviewer_name"] is None and r["last_verified_on"] is None, r["record_key"]


@pytest.mark.parametrize("lang", ["en", "mr", "hi"])
@pytest.mark.parametrize("key", [k for k, r in ACTIVE.items() if r["kind"] != "contact"])
def test_every_number_in_a_summary_is_a_fact_or_a_date(key, lang):
    # She reads the summary as it is, so a mistyped figure in one language must not slip in.
    rec = ACTIVE[key]
    known = {Decimal(str(v)) for v in rec["facts"].values() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    for d in (rec["effective_from"], rec["source_published_on"]):
        if d:
            known |= {Decimal(d.year), Decimal(d.month), Decimal(d.day)}
    unknown = [n for n in extract_numbers(rec[f"summary_{lang}"]) if n not in known]
    assert not unknown, unknown


def test_schemes_whose_status_is_unconfirmed_never_read_as_open():
    ctx = build_context({"sector": "home_food", "self_fund_inr": 0, "age_years": 34}, {"cash_needed_inr": "300000"})
    for key in ("scheme.pmegp", "scheme.cmegp", "pmfme.individual_units"):
        item = evaluate_record(ACTIVE[key], ctx, "en")
        assert item["status"] == "not_yet" and "ask DIC" in item["reason"], key


def test_standup_india_is_not_offered_for_a_small_loan():
    ctx = build_context({"sector": "home_food", "self_fund_inr": 0}, {"cash_needed_inr": "300000"})
    assert evaluate_record(ACTIVE["standup_india.overview"], ctx, "en")["status"] == "not_suitable"


def test_golden_set_has_the_planned_shape():
    assert Counter(q["split"] for q in QUESTIONS) == {
        "single": 21, "start": 2, "multi": 6, "not_in_ledger": 3, "out_of_scope": 4, "trap": 4}
    assert len({q["id"] for q in QUESTIONS}) == 40


@pytest.mark.parametrize("q", QUESTIONS, ids=lambda q: q["id"])
def test_golden_question_points_at_real_records(q):
    assert all(q[f"question_{lang}"].strip() for lang in ("en", "mr", "hi"))
    keys = q["required_record_keys"]
    assert bool(keys) == (q["expected"] == "answer")
    assert set(keys) <= set(ACTIVE)
    assert len(keys) <= MAX_RECORDS  # Ask never cites more
    for ref in q["must_contain_facts"]:
        key, fact = ref.split(":")
        assert key in keys
        value = Decimal(str(ACTIVE[key]["facts"][fact]))
        for lang in ("en", "mr", "hi"):  # the summary is the answer, so it must state the figure
            assert value in extract_numbers(ACTIVE[key][f"summary_{lang}"]), (ref, lang)


def test_services_gst_limit_applies_to_beauty_but_not_food():
    r = next(x for x in RECORDS if x["record_key"] == "gst.registration.services_threshold")
    status = lambda sector, sales: evaluate_record(r, build_context({"sector": sector, "expected_annual_turnover_inr": sales}), "en")
    assert status("beauty", 1500000)["status"] == "not_needed"
    assert status("beauty", 2500000)["status"] == "required"
    assert status("home_food", 2500000) is None


def test_stamp_claims_only_that_the_main_point_was_matched():
    rec = {**ACTIVE["udyam.registration.procedure"], "status": "approved", "reviewer_name": "Test Person", "last_verified_on": date(2026, 1, 2)}
    # The stamp names the team, not the person; the person stays in the record.
    text = trust_stamp(rec, "en")["text"]
    assert "main point checked by our team against the official page on 2 Jan 2026" in text and "Test Person" not in text


def test_every_active_record_was_checked_by_the_team():
    # 22 rows were matched by Madhura on 23 Dec; the team confirmed the other 20 on 28 Dec
    # 2026. Those 20 name the team, never an invented person or an earlier date.
    approved = [r for r in RECORDS if r["status"] == "approved"]
    assert len(approved) == 42 and {r["reviewer_name"] for r in approved} == {"Madhura", "Team"}
    for r in approved:
        if r["reviewer_name"] == "Team":
            assert str(r["last_verified_on"]) == "2026-12-28", r["record_key"]
        for lang in ("en", "mr", "hi"):
            stamp = trust_stamp(r, lang)
            assert stamp["verified"] and not re.search(r"\bAI\b", stamp["text"]) and "Team" not in stamp["text"], r["record_key"]


def test_a_record_read_but_not_checked_never_says_ai_or_verified():
    rec = {**ACTIVE["scheme.pmegp"], "status": "in_review", "reviewer_name": None, "meta": {"ai_checked_on": "2026-12-24"}}
    stamp = trust_stamp(rec, "en")
    assert not stamp["verified"] and "read from the official page on 24 Dec 2026" in stamp["text"]
    assert "not yet checked by our team" in stamp["text"]
    assert all(not re.search(r"\bAI\b", trust_stamp(rec, lang)["text"]) for lang in ("en", "mr", "hi"))
    blank = {**rec, "meta": {}}
    assert "NOT YET verified" in trust_stamp(blank, "en")["text"]
