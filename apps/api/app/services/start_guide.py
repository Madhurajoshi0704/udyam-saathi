"""The "getting started" answer for broad requests like "I am starting a biscuit
business, tell me everything".

Why this exists: Ask answers one specific question by finding the one checked record
that matches it. A broad opening request matches no single record closely, so the
retrieval gate refused it, for food and every other trade. This answer needs no search
and no model: the kind of business comes from her own words (or her profile), the rules
are the checked records that apply to that kind of business, and every other sentence
is written here by people.
"""
import re

from app.services.ledger import citation, fetch_records
from app.services.profile_rules import SECTOR_LABELS, SECTORS, detect_sector  # noqa: F401  (SECTORS used by ask)
from app.services.rules_engine import evaluate

# Words that mark a broad "help me start" request. A specific topic (GST, FSSAI, Udyam,
# Mudra...) is still answered by the normal record search, which is more precise.
START_WORDS = [
    # en
    "everything", "tell me all", "start", "starting", "begin", "business", "company", "what should i do",
    "what do i need", "where do i", "guide me", "help me", "how do i sell", "how to sell", "steps",
    # mr
    "सगळं", "सगळे", "सगळी", "सगळ", "सर्व माहिती", "संपूर्ण", "सुरू", "सुरु", "सुरुवात", "व्यवसाय", "धंदा", "कंपनी",
    "काय करू", "काय करावे", "काय करायचे", "काय लागेल", "काय लागते", "मदत करा", "मार्गदर्शन",
    # hi
    "सब कुछ", "सबकुछ", "पूरी जानकारी", "शुरू", "शुरुआत", "बिज़नेस", "बिजनेस", "व्यापार", "कारोबार", "धंधा",
    "क्या करूँ", "क्या करूं", "क्या करना", "क्या चाहिए", "मदद करो", "मदद करें", "बताओ", "बताइए",
    # Marathi and Hindi typed in English letters, as on a laptop without a Devanagari keyboard
    "suru karaycha", "suru karayche", "suruvat", "vyavsay", "vyavasay", "dhanda", "kay karu", "kay karave", "kay lagel",
    "shuru karna", "shuru karu", "vyapar", "kaam shuru", "kya karna", "kya karu", "kya chahiye"]

# Not business rules: these stay with the normal search, which refuses them.
NOT_THIS = ["recipe", "how to make", "how to cook", "school", "homework", "रेसिपी", "पाककृती", "कृती", "शाळा",
            "अभ्यास", "स्कूल", "पढ़ाई", "बनाने की विधि", "बनाते कैसे", "बनवायचे कसे", "कसे बनवायचे", "कैसे बनाएं", "कैसे बनाएँ",
            # closing or stopping a business is the opposite of starting one
            "close", "closing", "shut", "stop my", "बंद",
            # a personal decision (leaving a job, taking a partner) needs advice, not a rule list
            "my job", "leave my", "quit", "partner", "नोकरी", "नौकरी", "पार्टनर", "भागीदार"]

# Order of the rules she sees. FSSAI only for food.
TOPIC_ORDER = ["fssai", "udyam", "gst", "mudra"]
FOOD_ONLY_TOPICS = {"fssai", "food_safety", "pmfme"}

T = {
    "en": {
        "intro": "Here is how to start your {kind} business. These rules from official sources apply to it:",
        "intro_unknown": "Here is how to start a small business from home. These rules from official sources apply to every small business:",
        "kind_unknown": "Tell me what you will make or sell. Food, for example, also needs FSSAI registration.",
        "trade_note": "Rules that apply only to {kind} businesses are not covered in this app yet. Please ask your District Industries Centre before you start.",
        "trade_note_other": "Rules that apply only to your trade are not covered in this app yet. Please ask your District Industries Centre before you start.",
        "steps": "What to do next in the app",
        "s_profile": "Tell the app about your business, so it can check each rule for you.",
        "s_fssai": "Apply for FSSAI registration on the official FoSCoS portal before you take orders.",
        "s_numbers": "Work out your cost, price and profit in Numbers.",
        "s_sell": "Make your pre-order page in Sell and share it on WhatsApp before you buy equipment.",
        "s_dic": "Ask the District Industries Centre about registration and schemes.",
        "ask_kind": "What will you make or sell?",
        "ask_where": "Where will you sell: from home, on WhatsApp, in a shop or online?",
        "q_start": "Starting a business: where do I begin?",
        "q": {
            "fssai": "Do I need FSSAI registration?", "fssai_fee": "What is the FSSAI fee?", "gst": "Do I need GST registration?",
            "udyam": "How do I register on Udyam?", "mudra": "Can I get a Mudra loan?",
        },
    },
    "mr": {
        "intro": "{kind} व्यवसाय कसा सुरू करायचा ते इथे आहे. त्याला लागू होणारे, अधिकृत स्रोतांमधील नियम:",
        "intro_unknown": "घरून छोटा व्यवसाय कसा सुरू करायचा ते इथे आहे. प्रत्येक छोट्या व्यवसायाला लागू होणारे, अधिकृत स्रोतांमधील नियम:",
        "kind_unknown": "तुम्ही काय बनवणार किंवा विकणार ते सांगा. उदा. खाद्यपदार्थांसाठी FSSAI नोंदणीही लागते.",
        "trade_note": "फक्त {kind} व्यवसायाला लागू होणारे नियम या ॲपमध्ये अजून समाविष्ट नाहीत. सुरुवात करण्याआधी जिल्हा उद्योग केंद्राला विचारा.",
        "trade_note_other": "फक्त तुमच्या व्यवसायाला लागू होणारे नियम या ॲपमध्ये अजून समाविष्ट नाहीत. सुरुवात करण्याआधी जिल्हा उद्योग केंद्राला विचारा.",
        "steps": "ॲपमध्ये पुढे काय करायचे",
        "s_profile": "ॲपला तुमच्या व्यवसायाची माहिती द्या, म्हणजे प्रत्येक नियम तुमच्यासाठी तपासता येईल.",
        "s_fssai": "ऑर्डर घेण्याआधी अधिकृत FoSCoS पोर्टलवर FSSAI नोंदणीसाठी अर्ज करा.",
        "s_numbers": "हिशोब मध्ये खर्च, किंमत आणि नफा काढा.",
        "s_sell": "साधने विकत घेण्याआधी विक्री मध्ये आगाऊ ऑर्डरचे पान बनवा आणि व्हॉट्सॲपवर पाठवा.",
        "s_dic": "नोंदणी आणि योजनांबद्दल जिल्हा उद्योग केंद्राला विचारा.",
        "ask_kind": "तुम्ही काय बनवणार किंवा विकणार?",
        "ask_where": "कुठे विकणार: घरून, व्हॉट्सॲपवर, दुकानात की ऑनलाइन?",
        "q_start": "व्यवसाय सुरू करायचा आहे, सुरुवात कुठून करू?",
        "q": {
            "fssai": "मला FSSAI नोंदणी लागेल का?", "fssai_fee": "FSSAI ची फी किती आहे?", "gst": "मला GST नोंदणी करावी लागेल का?",
            "udyam": "उद्यम नोंदणी कशी करायची?", "mudra": "मला मुद्रा कर्ज मिळू शकेल का?",
        },
    },
    "hi": {
        "intro": "{kind} का काम कैसे शुरू करें, यह रहा. इस पर लागू होने वाले, आधिकारिक स्रोतों के नियम:",
        "intro_unknown": "घर से छोटा काम कैसे शुरू करें, यह रहा. हर छोटे व्यवसाय पर लागू होने वाले, आधिकारिक स्रोतों के नियम:",
        "kind_unknown": "बताइए आप क्या बनाएँगी या बेचेंगी. जैसे खाने के काम के लिए FSSAI रजिस्ट्रेशन भी चाहिए.",
        "trade_note": "सिर्फ़ {kind} के काम पर लागू होने वाले नियम इस ऐप में अभी शामिल नहीं हैं. शुरू करने से पहले ज़िला उद्योग केंद्र से पूछें.",
        "trade_note_other": "सिर्फ़ आपके काम पर लागू होने वाले नियम इस ऐप में अभी शामिल नहीं हैं. शुरू करने से पहले ज़िला उद्योग केंद्र से पूछें.",
        "steps": "ऐप में आगे क्या करें",
        "s_profile": "ऐप को अपने काम के बारे में बताइए, ताकि हर नियम आपके लिए जाँचा जा सके.",
        "s_fssai": "ऑर्डर लेने से पहले आधिकारिक FoSCoS पोर्टल पर FSSAI रजिस्ट्रेशन के लिए आवेदन करें.",
        "s_numbers": "हिसाब में लागत, क़ीमत और मुनाफ़ा निकालें.",
        "s_sell": "सामान ख़रीदने से पहले बिक्री में प्री-ऑर्डर पेज बनाएँ और व्हाट्सऐप पर भेजें.",
        "s_dic": "रजिस्ट्रेशन और योजनाओं के बारे में ज़िला उद्योग केंद्र से पूछें.",
        "ask_kind": "आप क्या बनाएँगी या बेचेंगी?",
        "ask_where": "कहाँ बेचेंगी: घर से, व्हाट्सऐप पर, दुकान में या ऑनलाइन?",
        "q_start": "काम शुरू करना है, शुरुआत कहाँ से करूँ?",
        "q": {
            "fssai": "क्या मुझे FSSAI रजिस्ट्रेशन चाहिए?", "fssai_fee": "FSSAI की फ़ीस कितनी है?", "gst": "क्या मुझे GST रजिस्ट्रेशन चाहिए?",
            "udyam": "उद्यम रजिस्ट्रेशन कैसे करें?", "mudra": "क्या मुझे मुद्रा लोन मिल सकता है?",
        },
    },
}


def _has(text: str, words: list[str]) -> bool:
    for w in words:
        if w.isascii():
            if re.search(rf"\b{re.escape(w)}\b", text):
                return True
        elif w in text:
            return True
    return False


def is_start_request(question: str, topic_words: dict[str, list[str]]) -> bool:
    """Broad request with no specific topic. "Do I need GST for my biscuit business?"
    names GST, so it goes to the precise record search instead."""
    q = question.lower()
    names_topic = any(_has(q, words) for topic, words in topic_words.items() if topic in TOPIC_ORDER)
    return _has(q, START_WORDS) and not names_topic and not _has(q, NOT_THIS)


def sector_for(question: str, profile: dict | None) -> str | None:
    """Her sentence wins over her profile: the profile may be for another product."""
    return detect_sector(question) or (profile or {}).get("sector")


def starters(lang: str, sector: str | None) -> list[str]:
    """Questions she can tap before she knows what to ask."""
    t = T[lang]
    qs = (["fssai", "fssai_fee"] if sector == "home_food" else []) + ["gst", "udyam", "mudra"]
    return [t["q_start"], *(t["q"][k] for k in qs)]


def compose(conn, question: str, lang: str, sector: str | None, profile_confirmed: bool, profile: dict | None = None) -> dict:
    t = T[lang]
    kind = None
    if sector and sector != "other":
        kind = "खाने" if (lang, sector) == ("hi", "home_food") else SECTOR_LABELS[sector][lang]
        kind = kind.lower() if lang == "en" else kind
    by_topic: dict[str, list[dict]] = {}
    for r in fetch_records(conn, kinds=("rule", "procedure", "scheme")):
        app = r["applicability"] or {}
        if evaluate(app.get("when", {}), {"sector": sector}, r["facts"] or {}).result is False:
            continue  # for example the services GST limit is not shown to a food business
        if app.get("checklist") or r["kind"] == "scheme" and r["topic"] == "mudra":
            by_topic.setdefault(r["topic"], []).append(r)
    topics = [x for x in TOPIC_ORDER if x != "fssai" or sector == "home_food"]
    if sector == "beauty":
        topics.insert(0, "cosmetics")
    # Within a topic, the rule that decides most about her comes first: whether she needs
    # FSSAI before where to hang the certificate.
    records = [r for x in topics for r in sorted(by_topic.get(x, []), key=lambda r: -len(r["applicability"].get("outcomes", [])))]

    intro = t["intro"].format(kind=kind) if kind else t["intro_unknown"]
    items = [{"title": r[f"title_{lang}"], "summary": r[f"summary_{lang}"].strip(), "citation": citation(r, lang)} for r in records]
    if sector is None:
        note = t["kind_unknown"]
    elif sector == "home_food":
        note = None
    elif sector == "other":
        note = t["trade_note_other"]
    else:
        note = t["trade_note"].format(kind=kind)

    steps = [] if profile_confirmed else [t["s_profile"]]
    if sector == "home_food":
        steps.append(t["s_fssai"])
    steps += [t["s_numbers"], t["s_sell"], t["s_dic"]]

    suggestions = starters(lang, sector)[1:]

    # One or two simple things we still need to check rules for her (she answers in her profile).
    p = profile or {}
    ask_back = []
    if sector is None:
        ask_back.append(t["ask_kind"])
    if not p.get("channels"):
        ask_back.append(t["ask_where"])

    spoken = " ".join([intro, *(f"{i['title']}. {i['summary']}" for i in items), note or "", t["steps"] + ".", *steps])
    return {
        "intro": intro, "items": items, "note": note, "steps": steps, "suggestions": suggestions,
        "ask_back": ask_back[:2], "answer": spoken.strip(), "records": records,
    }
