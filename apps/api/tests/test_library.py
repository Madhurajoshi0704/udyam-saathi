"""The official-document library: file checks, search, and the code check on the model's answer.
The passage below is test data, not taken from a real document."""
import app.library as library
from app.library import load_files, validate
from app.services.library_answer import check

PASSAGE = {
    "key": "test#1", "lang": "en", "page": 3, "heading": "Penalty", "doc_id": "test", "title": "Test Act",
    "issuer": "Test", "source_url": "https://example.gov.in/act.pdf", "published_on": None, "read_on": "2026-12-23",
    "topics": ["fssai"], "sectors": ["home_food"],
    "text": "Any person who carries on a food business without registration shall be punishable with a fine "
            "which may extend to two lakh rupees, as provided in this section of the test text.",
}


def test_every_document_file_is_valid():
    load_files()   # raises with every problem listed


def test_validate_catches_short_passages_and_repeated_ids():
    doc = {"doc_id": "d", "title": "t", "issuer": "i", "source_url": "https://x.gov.in", "published_on": None,
           "read_on": "2026-12-23", "topics": [], "sectors": ["all"],
           "passages": [{"id": "1", "text": "too short"}, {"id": "1", "text": " ".join(["word"] * 30)}]}
    errs = validate(doc, "d.json")
    assert any("words" in e for e in errs) and any("repeated" in e for e in errs)


def test_quote_must_be_in_the_passage_and_numbers_in_the_quote():
    shown = {"p1": PASSAGE}
    good = {"passage": "p1", "quote": "shall be punishable with a fine which may extend to two lakh rupees",
            "answer": "Selling food without registration can bring a fine of up to 2 lakh rupees."}
    assert check(good, shown, "en")[0] is PASSAGE   # "two lakh" in the law, "2 lakh" in the answer
    assert check({**good, "quote": "shall be punishable with a fine of ten lakh rupees"}, shown, "en")[1] == "quote_not_in_document"
    assert check({**good, "answer": "The fine can be up to 5 lakh rupees."}, shown, "en")[1] == "number_not_in_quote"
    assert check({**good, "passage": "none"}, shown, "en")[1] == "no_passage"
    assert check({**good, "answer": "The fine is large."}, shown, "mr")[1] == "wrong_language"


def test_search_ranks_the_matching_passage_and_respects_sector(monkeypatch):
    other = {**PASSAGE, "key": "test#2", "text": "Labels on packets must show the date of manufacture and the net weight " * 2,
             "sectors": ["all"]}
    monkeypatch.setattr(library, "passages", lambda: (other, PASSAGE))
    assert library.search(["penalty", "without registration"], "fine for selling", "home_food")[0]["key"] == "test#1"
    assert [p["key"] for p in library.search(["penalty", "without registration"], "fine", "clothing")] == ["test#2"]


def test_near_exact_quote_shows_the_documents_own_words():
    p = {**PASSAGE, "text": PASSAGE["text"].replace("registration", "registration in Devanagari script")}
    pick = {"passage": "p1", "quote": "without registration in Devnagari script shall be punishable with a fine",
            "answer": "Selling food without registration can bring a fine."}
    assert check(pick, {"p1": p}, "en")[0] is p and "Devanagari" in pick["quote"]


def test_quote_must_be_about_what_she_asked():
    pick = {"passage": "p1", "quote": "shall be punishable with a fine which may extend to two lakh rupees",
            "answer": "There is a fine of up to 2 lakh rupees."}
    assert check(dict(pick), {"p1": PASSAGE}, "en", "fine for a wrong label on my packet", ["labelling penalty"])[1] == "quote_not_about_question"
    pick["quote"] = "carries on a food business without registration shall be punishable with a fine"
    pick["answer"] = "Selling food without registration can bring a fine."
    assert check(dict(pick), {"p1": PASSAGE}, "en", "fine for selling food without registration", ["penalty"])[0] is PASSAGE


def test_an_answer_that_says_the_passage_has_nothing_is_dropped():
    from app.services.library_answer import check
    text = ("Food Business Operators shall ensure that the Registering or Licensing Authority always has "
            "up-to-date information on their food business establishments and shall inform the relevant Authority.")
    shown = {"p1": {"text": text}}
    pick = {"passage": "p1", "quote": text[:120],
            "answer": "कोल्हापुर नगर निगम की इजाज़त के बारे में इस गद्यांश में कोई जानकारी नहीं दी गई है।"}
    passage, reason = check(pick, shown, "hi")
    assert passage is None and reason == "says_no_information"


def test_an_answer_that_places_her_case_under_a_category_is_dropped():
    from app.services.library_answer import check
    text = ("Petty food business operator means any food manufacturer who manufactures or sells any article of food "
            "himself or a petty retailer, hawker, itinerant vendor or temporary stall holder.")
    pick = {"passage": "p1", "quote": text[:140],
            "answer": "Selling bhaji in old newspaper is included under petty food business operator."}
    passage, reason = check(pick, {"p1": {"text": text}}, "en")
    assert passage is None and reason == "judges_her_case"
