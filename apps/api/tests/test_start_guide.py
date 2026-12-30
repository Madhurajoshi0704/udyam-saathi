"""Broad "help me start" requests get the getting-started answer; food rules only for food."""


def _ask(client, h, q, lang="en"):
    r = client.post("/api/v1/ask", json={"question": q, "lang": lang}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_biscuit_company_gets_food_rules(client, auth):
    _, h = auth
    for q, lang in [("I am starting the biscuit company, tell me everything.", "en"),
                    ("मला बिस्किटचा व्यवसाय सुरू करायचा आहे", "mr"),
                    ("मैं बिस्कुट का बिज़नेस शुरू करना चाहती हूँ, सब कुछ बताओ", "hi")]:
        a = _ask(client, h, q, lang)
        keys = [i["citation"]["record_key"] for i in a["items"]]
        assert a["kind"] == "start" and a["answered"]
        assert keys[0] == "fssai.registration.turnover_threshold" and "udyam.registration.procedure" in keys
        assert a["steps"] and a["suggestions"]


def test_clothes_get_common_rules_and_no_food(client, auth):
    _, h = auth
    for q, lang in [("Business is about clothes, tell me everything.", "en"), ("मी घरी ब्लाउज शिवते, मला सगळी माहिती सांगा", "mr")]:
        a = _ask(client, h, q, lang)
        keys = [i["citation"]["record_key"] for i in a["items"]]
        assert a["kind"] == "start"
        assert not any(k.startswith("fssai") for k in keys) and "gst.registration.goods_threshold" in keys
        assert a["note"]   # says plainly that trade rules are not checked
        assert not any("FSSAI" in s for s in a["steps"] + a["suggestions"])


def test_out_of_scope_still_refused_with_next_questions(client, auth):
    _, h = auth
    for q in ["biscuit recipe tell me everything", "who will win the cricket match"]:
        a = _ask(client, h, q)
        assert not a["answered"] and a["suggestions"]
        assert all("FoSCoS" not in x["title"] for x in a["handoff"])


def test_starters(client, auth):
    _, h = auth
    r = client.get("/api/v1/ask/starters?lang=mr", headers=h)
    assert r.status_code == 200 and len(r.json()) >= 3


def test_beauty_business_sees_the_cosmetics_licence_and_services_limit(client, auth):
    _, h = auth
    a = _ask(client, h, "I am starting a beauty parlour business, tell me everything")
    keys = [i["citation"]["record_key"] for i in a["items"]]
    assert keys[0] == "cosmetics.manufacturing_licence" and "gst.registration.services_threshold" in keys


def test_food_business_does_not_see_the_services_limit(client, auth):
    _, h = auth
    a = _ask(client, h, "I am starting a biscuit business, tell me everything")
    assert "gst.registration.services_threshold" not in [i["citation"]["record_key"] for i in a["items"]]
