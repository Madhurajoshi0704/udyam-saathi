"""The sentence under her numbers, written by people and filled by code.

A live test with sarvam-105b (22 Dec 2026) showed why the model no longer writes this:
it answered in English to a Marathi user, put a scenario's margin where her own margin
belonged, and added loan advice. Every number was real, but the sentences were wrong.
Same rule as the Ask box: the model never writes a claim she reads.
"""
from app.services.verifier import fill_placeholders

# Built from parts: the "one-time costs come back" sentence is left out when there are none
# (it read "You get back your one-time costs of 0 after 0 pieces"), and services speak of
# customers, not pieces made.
KEEP = {
    "en": "Each piece costs you {{variable_cost_per_piece}} to make and you keep {{contribution_per_piece}} per piece, a margin of {{margin_pct}}.",
    "mr": "एक नग बनवायला {{variable_cost_per_piece}} खर्च येतो आणि प्रत्येक नगामागे तुमच्याकडे {{contribution_per_piece}} राहतात, म्हणजे {{margin_pct}} नफा.",
    "hi": "एक पीस बनाने में {{variable_cost_per_piece}} लगते हैं और हर पीस पर आपके पास {{contribution_per_piece}} बचते हैं, यानी {{margin_pct}} मार्जिन.",
}
KEEP_SVC = {
    "en": "Each customer costs you {{variable_cost_per_piece}} in materials and you keep {{contribution_per_piece}} per customer, a margin of {{margin_pct}}.",
    "mr": "एका ग्राहकासाठी साहित्याचा खर्च {{variable_cost_per_piece}} येतो आणि प्रत्येक ग्राहकामागे तुमच्याकडे {{contribution_per_piece}} राहतात, म्हणजे {{margin_pct}} नफा.",
    "hi": "एक ग्राहक पर सामान का ख़र्च {{variable_cost_per_piece}} आता है और हर ग्राहक पर आपके पास {{contribution_per_piece}} बचते हैं, यानी {{margin_pct}} मार्जिन.",
}
BACK = {
    "en": " You get back your one-time costs of {{one_time_total}} after {{breakeven_units}} pieces.",
    "mr": " {{breakeven_units}} नग विकल्यावर एकदाचा खर्च {{one_time_total}} परत मिळतो.",
    "hi": " {{breakeven_units}} पीस बेचने पर एक बार का ख़र्च {{one_time_total}} वापस आ जाता है.",
}
BACK_SVC = {
    "en": " You get back your one-time costs of {{one_time_total}} after {{breakeven_units}} customers.",
    "mr": " {{breakeven_units}} ग्राहकांनंतर एकदाचा खर्च {{one_time_total}} परत मिळतो.",
    "hi": " {{breakeven_units}} ग्राहकों के बाद एक बार का ख़र्च {{one_time_total}} वापस आ जाता है.",
}
CASH = {"en": " To start, keep {{cash_needed}} ready.", "mr": " सुरुवातीला {{cash_needed}} तयार ठेवा.", "hi": " शुरू करने के लिए {{cash_needed}} तैयार रखें."}
LOSS = {
    "en": "Each piece costs you {{variable_cost_per_piece}} to make, which is more than your selling price, so every sale loses money. Raise the price or lower the cost before you start.",
    "mr": "एक नग बनवायला {{variable_cost_per_piece}} खर्च येतो, जो विक्री किमतीपेक्षा जास्त आहे, म्हणून प्रत्येक विक्रीत तोटा होतो. सुरुवात करण्यापूर्वी किंमत वाढवा किंवा खर्च कमी करा.",
    "hi": "एक पीस बनाने में {{variable_cost_per_piece}} लगते हैं, जो बिक्री क़ीमत से ज़्यादा है, इसलिए हर बिक्री में घाटा है. शुरू करने से पहले क़ीमत बढ़ाएँ या लागत घटाएँ.",
}
WARN = {
    "price_below_cost": {
        "en": " Right now the price is below the cost, so each sale loses money. Please raise the price or lower the cost.",
        "mr": " सध्या किंमत खर्चापेक्षा कमी आहे, म्हणून प्रत्येक विक्रीत तोटा होतो. किंमत वाढवा किंवा खर्च कमी करा.",
        "hi": " अभी क़ीमत लागत से कम है, इसलिए हर बिक्री में घाटा है. क़ीमत बढ़ाएँ या लागत घटाएँ.",
    },
    "thin_margin": {
        "en": " Your margin is thin, so small cost increases can hurt.",
        "mr": " तुमचा नफा कमी आहे, त्यामुळे थोडा खर्च वाढला तरी फटका बसू शकतो.",
        "hi": " आपका मार्जिन कम है, इसलिए थोड़ी लागत बढ़ने से भी नुक़सान हो सकता है.",
    },
}


def explain(lang: str, warnings: list[str], values: dict[str, str], service: bool = False, has_one_time: bool = True) -> str:
    if "price_below_cost" in warnings:
        template = LOSS[lang]
    else:
        back = (BACK_SVC if service else BACK)[lang] if has_one_time else ""
        template = (KEEP_SVC if service else KEEP)[lang] + back + CASH[lang] + "".join(WARN.get(w, {}).get(lang, "") for w in warnings)
    text, check = fill_placeholders(template, values)
    if not check.ok:  # a template names a value the engine did not produce: a bug, not her problem
        raise ValueError(f"explanation template broken: {check.reasons}")
    return text
