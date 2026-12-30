"""Didi Network: official help from the Rule Ledger, and women she could learn from.

Today every person here is an example profile (is_demo), shown with that label. The
database refuses a non-example row unless someone is named in verified_by.

Matching is plain and explainable: same district, a shared language, a product in
common. No model is involved, and the reasons are shown to her.
Intros are pre-written sentences with her details filled in; she reads them before
anything is sent, and an example profile can never receive one.
"""
from uuid import UUID

from psycopg import Connection

from app.core.errors import ApiError
from app.services.ledger import citation, fetch_records
from app.services.profile import get_profile
from app.services.profile_rules import MH_DISTRICTS, PRODUCTS, local_name

ASKS = ("pricing", "fssai", "first_customers", "packaging", "loans")

INTRO = {
    "en": "Hello {name}, I am starting a small {product} business from home in {district}. {ask} "
          "Could you spare 15 minutes for a call? I found you through UdyamSaathi.",
    "mr": "नमस्कार {name}ताई, मी {district}मध्ये घरून {product} विकायला सुरुवात करत आहे. {ask} "
          "तुम्हाला १५ मिनिटे बोलायला वेळ मिळेल का? तुमचे नाव मला UdyamSaathi वर मिळाले.",
    "hi": "नमस्ते {name} दीदी, मैं {district} में घर से {product} का छोटा काम शुरू कर रही हूँ. {ask} "
          "क्या आप 15 मिनट बात करने का समय निकाल सकती हैं? आपका नाम मुझे UdyamSaathi पर मिला.",
}
ASK_LINE = {
    "pricing": {"en": "I would like to learn how you set your prices.", "mr": "तुम्ही किंमत कशी ठरवता ते शिकायचे आहे.",
                "hi": "मैं जानना चाहती हूँ कि आप क़ीमत कैसे तय करती हैं."},
    "fssai": {"en": "I would like to know how you did your FSSAI registration.", "mr": "तुम्ही FSSAI नोंदणी कशी केली ते जाणून घ्यायचे आहे.",
              "hi": "मैं जानना चाहती हूँ कि आपने FSSAI रजिस्ट्रेशन कैसे किया."},
    "first_customers": {"en": "I would like to know how you found your first customers.", "mr": "तुम्हाला पहिले ग्राहक कसे मिळाले ते जाणून घ्यायचे आहे.",
                        "hi": "मैं जानना चाहती हूँ कि आपको पहले ग्राहक कैसे मिले."},
    "packaging": {"en": "I would like advice on packing and labels.", "mr": "पॅकिंग आणि लेबलबद्दल सल्ला हवा आहे.",
                  "hi": "पैकिंग और लेबल के बारे में सलाह चाहिए."},
    "loans": {"en": "I would like to understand how you got your first loan.", "mr": "तुम्हाला पहिले कर्ज कसे मिळाले ते समजून घ्यायचे आहे.",
              "hi": "मैं समझना चाहती हूँ कि आपको पहला लोन कैसे मिला."},
}


def _match(p: dict, me: dict, lang: str) -> list[str]:
    reasons = []
    if me.get("district") and p["district"] == me["district"]:
        reasons.append("same_district")
    if lang in (p["languages"] or []):
        reasons.append("speaks_your_language")
    product = (me.get("product_summary") or "").lower()
    if product and any(s and s in product for s in p["sectors"] or []):
        reasons.append("same_product")
    return reasons


def directory(conn: Connection, user_id: UUID, lang: str) -> dict:
    me = get_profile(conn, user_id) or {}
    food = me.get("sector") in (None, "home_food")
    offices = [
        {"title": c[f"title_{lang}"], "summary": c[f"summary_{lang}"], "source_url": c["source_url"], "citation": citation(c, lang)}
        for c in fetch_records(conn, kinds=("contact",))
        # FoSCoS is the food portal; it is no help for clothes, beauty or crafts.
        if food or set((c["applicability"] or {}).get("handoff_topics", [])) - {"fssai"}
    ]
    rows = conn.execute("SELECT * FROM network_profiles ORDER BY created_at, name").fetchall()
    people = []
    for p in rows:
        reasons = _match(p, me, lang)
        people.append({
            "id": p["id"], "kind": p["kind"], "name": shown_name(p["name"], lang), "district": local_name(p["district"], MH_DISTRICTS, lang),
            "languages": p["languages"], "helps_with": [h for h in p["helps_with"] if food or h != "fssai"],
            "bio": p[f"bio_{lang}"] or p["bio_en"], "is_demo": p["is_demo"], "match": reasons,
        })
    # Closest first: district counts most, then a shared product, then language.
    weight = {"same_district": 4, "same_product": 2, "speaks_your_language": 1}
    people.sort(key=lambda x: -sum(weight[r] for r in x["match"]))
    return {"offices": offices, "people": people}


# The example profiles are stored with Marathi names. In English she reads them in English
# letters ("Hello Sunanda", not "Hello सुनंदा").
LATIN_NAMES = {"सविता": "Savita", "प्रिया": "Priya", "शबाना": "Shabana", "रेखा": "Rekha", "अनिता": "Anita", "मीना": "Meena", "सुनंदा": "Sunanda",
               "वंदना": "Vandana", "सखी महिला बचत गट": "Sakhi Mahila Bachat Gat"}


def shown_name(name: str, lang: str) -> str:
    return LATIN_NAMES.get(name, name) if lang == "en" else name


def draft_intro(conn: Connection, user_id: UUID, profile_id: UUID, ask: str, lang: str) -> dict:
    p = conn.execute("SELECT * FROM network_profiles WHERE id = %s", (profile_id,)).fetchone()
    if not p:
        raise ApiError(404, "NOT_FOUND", "No such profile")
    me = get_profile(conn, user_id)
    if not me or not me["confirmed_at"]:
        raise ApiError(409, "PROFILE_NOT_CONFIRMED", "Confirm your profile first")
    text = INTRO[lang].format(
        name=shown_name(p["name"], lang), product=local_name(me["product_summary"], PRODUCTS, lang) or "",
        district=local_name(me["district"], MH_DISTRICTS, lang) or "", ask=ASK_LINE[ask][lang],
    )
    row = conn.execute(
        "INSERT INTO mentor_requests (user_id, network_profile_id, intro_text) VALUES (%s, %s, %s) RETURNING id",
        (user_id, profile_id, text),
    ).fetchone()
    # An example profile has nobody behind it, so the app offers no way to send.
    return {"request_id": row["id"], "text": text, "can_send": not p["is_demo"]}
