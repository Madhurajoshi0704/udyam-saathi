from app.services.advice import check


def test_check_drops_placeholders_wrong_language_official_and_foreign_numbers():
    pts = ["...", "Ask your first ten customers on WhatsApp to tell one friend each.",
           "Register under FSSAI before you sell to shops.", "Sell 500 packets in your first month to break even."]
    kept, removed = check(pts, "price 200 per packet", "en")
    assert kept == [pts[1]]
    assert sorted(removed) == ["number_not_hers", "official_claim", "too_short"]
    kept, removed = check(["Take good photos in daylight near a window."], "", "mr")
    assert kept == [] and removed == ["wrong_language"]


def test_gap_keeps_no_phone_or_email():
    from app.services.ask import gap

    class Conn:
        def execute(self, sql, params):
            self.params = params

    c = Conn()
    gap(c, "मेरा नंबर ९८७६५ ४३२१० है, mail me at a@b.in, should I sell on Instagram?", "hi", "advice", None, "advice_blocked")
    assert "98765" not in c.params[0] and "a@b.in" not in c.params[0] and "Instagram" in c.params[0]


def test_check_reads_whole_words_and_allows_small_counts():
    kept, _ = check(["Contact three old customers and ask them to tell 2 friends each.",
                     "अपने मोहल्ले के 5 लोगों से बात कर लें और उन्हें चखने के लिए दें."], "", "en")
    assert len(kept) == 2
    kept, removed = check(["Keep a margin of 5% on every packet you sell to shops."], "", "en")
    assert kept == [] and removed == ["number_not_hers"]


def test_check_blocks_notes_about_the_answer():
    kept, removed = check(["खाली स्ट्रिंग क्योंकि कोई व्यावसायिक जानकारी नहीं है", "Empty string here because no business info was given."], "", "en")
    assert kept == [] and removed == ["not_advice", "not_advice"]


def test_model_refusal_and_repeats_are_not_advice():
    from app.services.advice import check
    refusal = "हा प्रश्न तुमच्या व्यवसायाशी संबंधित नसल्यामुळे, मी येथे काहीही लिहित नाही."
    kept, removed = check([refusal, refusal, refusal], "", "mr")
    assert kept == [] and set(removed) == {"not_advice"}
    good = "पहिल्या महिन्यात थोडेच मोदक बनवा आणि आधी ऑर्डर घ्या."
    kept, removed = check([good, good], "", "mr")
    assert kept == [good] and removed == ["repeated"]


def test_json_with_a_sentence_around_it_still_reads():
    from app.llm.sarvam_llm import parse_json
    assert parse_json('Here you go: {"point_1": "a b c d"} Hope it helps.') == {"point_1": "a b c d"}


def test_echoed_instructions_are_not_advice():
    from app.services.advice import check
    kept, removed = check(["point_1 here, in language given as lang, with 1-2 sentences and one concrete action."], "", "en")
    assert kept == [] and removed == ["not_advice"]


def test_advice_is_translated_not_rewritten(monkeypatch):
    from app.llm.base import LLMResult
    from app.services import advice
    seen = {}

    class Translator:
        provider, model = "test", "t"

        def generate_json(self, task, system, user, schema, context):
            seen["user"] = user
            return LLMResult(data={"point_1": "आधी थोडे बिस्किट बनवा आणि ओळखीच्या लोकांना चव द्या.", "point_2": "", "point_3": ""},
                             provider="test", model="t")

    monkeypatch.setattr(advice, "get_llm", lambda: Translator())
    out = advice.translate(["Make a small batch first and let people you know taste it."], "mr")
    assert "Make a small batch first" in seen["user"] and "lang: mr" in seen["user"]
    assert out["points"] == ["आधी थोडे बिस्किट बनवा आणि ओळखीच्या लोकांना चव द्या."]


def test_advice_written_as_if_it_were_her_is_dropped():
    from app.services.advice import check
    kept, removed = check([
        "I have not told you about my business yet, so I cannot say if this answer is for me.",
        "मी अजून माझ्या व्यवसायाबद्दल सांगितले नाही, त्यामुळे हे उत्तर माझ्यासाठी आहे का ते सांगता येत नाही.",
        "Visit the DIC office with your product sample and ask which papers they need.",
    ], "", "en")
    assert kept == ["Visit the DIC office with your product sample and ask which papers they need."]
    assert removed.count("not_advice") == 2


def test_foreign_money_and_the_other_language_are_dropped():
    from app.services.advice import check
    kept, removed = check(["Keep your price of $5 and tell buyers why it costs more."], "", "en")
    assert kept == [] and removed == ["foreign_money"]
    marathi = "तुमच्या लोणच्याचा फोटो दिवसा उजेडात काढा आणि किंमत लिहा, म्हणजे लोकांना लगेच कळेल."
    hindi = "अपने अचार की फोटो दिन की रोशनी में लें और कीमत लिखें, ताकि लोगों को तुरंत पता चले कि यह कितने का है."
    assert check([marathi], "", "hi") == ([], ["wrong_language"])
    assert check([hindi], "", "hi")[0] == [hindi]
    assert check([marathi], "", "mr")[0] == [marathi]


def test_good_advice_in_english_for_a_hindi_user_is_translated(monkeypatch):
    from app.llm.base import LLMResult
    from app.services import advice

    class English:
        provider, model = "test", "e"

        def generate_json(self, task, system, user, schema, context):
            return LLMResult(data={"point_1": "Take the photo of your pickle jar in daylight, near a window.",
                                   "point_2": "Write the price and how to order under each photo.", "point_3": ""},
                             provider="test", model="e")

    hindi = "अचार के डिब्बे की फोटो दिन की रोशनी में, खिड़की के पास लें."
    monkeypatch.setattr(advice, "get_llm", lambda: English())
    monkeypatch.setattr(advice, "her_situation", lambda conn, uid: {})
    monkeypatch.setattr(advice, "describe", lambda sit: "")
    monkeypatch.setattr(advice, "translate", lambda pts, lang, src=None: {"points": [hindi], "removed": [], "raw": [hindi],
                                                                            "version": "t", "provider": "test", "model": "t"})
    out = advice.advise(None, None, "व्हाट्सऐप पर अचार की फोटो कैसे डालूँ?", "hi", "")
    assert out["points"] == [hindi]
