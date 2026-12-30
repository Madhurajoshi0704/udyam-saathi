"""Profile helpers that need no AI: the district list, a keyword extractor
(used by the mock LLM and as a safety net), and templated follow-up questions.
"""
import re

from app.services.indian_numbers import to_ascii_digits

# The 36 districts of Maharashtra (English names are stored; aliases help matching).
MH_DISTRICTS = {
    "Ahilyanagar": ["ahilyanagar", "ahmednagar", "अहिल्यानगर", "अहमदनगर"],
    "Akola": ["akola", "अकोला"],
    "Amravati": ["amravati", "अमरावती"],
    "Beed": ["beed", "बीड"],
    "Bhandara": ["bhandara", "भंडारा"],
    "Buldhana": ["buldhana", "बुलढाणा"],
    "Chandrapur": ["chandrapur", "चंद्रपूर", "चंद्रपुर"],
    "Chhatrapati Sambhajinagar": ["sambhajinagar", "aurangabad", "संभाजीनगर", "औरंगाबाद"],
    "Dharashiv": ["dharashiv", "osmanabad", "धाराशिव", "उस्मानाबाद"],
    "Dhule": ["dhule", "धुळे", "धुले"],
    "Gadchiroli": ["gadchiroli", "गडचिरोली"],
    "Gondia": ["gondia", "गोंदिया"],
    "Hingoli": ["hingoli", "हिंगोली"],
    "Jalgaon": ["jalgaon", "जळगाव", "जलगांव"],
    "Jalna": ["jalna", "जालना"],
    "Kolhapur": ["kolhapur", "कोल्हापूर", "कोल्हापुर"],
    "Latur": ["latur", "लातूर", "लातुर"],
    "Mumbai City": ["mumbai", "मुंबई"],
    "Mumbai Suburban": ["mumbai suburban", "मुंबई उपनगर"],
    "Nagpur": ["nagpur", "नागपूर", "नागपुर"],
    "Nanded": ["nanded", "नांदेड"],
    "Nandurbar": ["nandurbar", "नंदुरबार"],
    "Nashik": ["nashik", "nasik", "नाशिक", "नासिक"],
    "Palghar": ["palghar", "पालघर"],
    "Parbhani": ["parbhani", "परभणी"],
    "Pune": ["pune", "poona", "पुणे", "पुण्या"],
    "Raigad": ["raigad", "रायगड"],
    "Ratnagiri": ["ratnagiri", "रत्नागिरी"],
    "Sangli": ["sangli", "सांगली"],
    "Satara": ["satara", "सातारा"],
    "Sindhudurg": ["sindhudurg", "सिंधुदुर्ग"],
    "Solapur": ["solapur", "सोलापूर", "सोलापुर"],
    "Thane": ["thane", "ठाणे"],
    "Wardha": ["wardha", "वर्धा"],
    "Washim": ["washim", "वाशिम"],
    "Yavatmal": ["yavatmal", "यवतमाळ"],
}

PRODUCTS = {
    "ukadiche modak": ["ukadiche modak", "उकडीचे मोदक", "उकडीचा मोदक"],
    "modak": ["modak", "मोदक"],
    "ladoo": ["ladoo", "laddu", "लाडू", "लड्डू"],
    "chakli": ["chakli", "चकली"],
    "pickle": ["pickle", "लोणचे", "अचार"],
    "papad": ["papad", "पापड"],
    "tiffin meals": ["tiffin", "dabba", "डबा", "टिफिन"],
    "puran poli": ["puran poli", "पुरणपोळी", "पुरण पोळी"],
    "blouse stitching": ["blouse", "ब्लाउज"],
    "sarees": ["saree", "sari", "साडी", "साड्या", "साड़ी"],
    "kurtis": ["kurti", "कुर्ती", "कुर्त्या"],
    "tailoring": ["tailor", "stitching", "शिवणकाम", "शिवण", "सिलाई", "दर्जी"],
    "clothes": ["clothes", "clothing", "garment", "कपडे", "कपड़े"],
    "mehendi": ["mehendi", "mehndi", "मेहंदी"],
    "beauty parlour": ["parlour", "parlor", "salon", "पार्लर", "सलून"],
    "candles": ["candle", "मेणबत्ती", "मेणबत्त्या", "मोमबत्ती"],
    "jewellery": ["jewellery", "jewelry", "दागिने", "गहने", "ज्वेलरी"],
    "handmade crafts": ["craft", "हस्तकला", "हस्तशिल्प"],
}

# The kind of business. Only food has trade-specific rules checked so far (FSSAI); every
# kind gets the rules for all small businesses (Udyam, GST for goods, Mudra).
SECTORS = ("home_food", "clothing", "beauty", "crafts", "other")
SECTOR_WORDS = {
    "clothing": ["clothes", "clothing", "cloth", "garment", "tailor", "stitching", "blouse", "saree", "sari", "kurti",
                 "dress", "embroidery", "कपडे", "कपडा", "कापड", "शिवण", "शिलाई", "ब्लाउज", "साडी", "साड्या", "कुर्ती",
                 "ड्रेस", "भरतकाम", "कपड़े", "कपड़ा", "सिलाई", "दर्जी", "साड़ी", "कढ़ाई"],
    "beauty": ["beauty", "parlour", "parlor", "salon", "mehendi", "mehndi", "makeup", "cosmetic", "soap", "साबण", "साबुन", "ब्युटी", "ब्यूटी", "पार्लर",
               "मेहंदी", "मेकअप", "सलून"],
    "crafts": ["craft", "handicraft", "jewellery", "jewelry", "candle", "diya", "rakhi", "quilling", "हस्तकला",
               "दागिने", "मेणबत्ती", "पणती", "राखी", "गहने", "मोमबत्ती", "दिया", "हस्तशिल्प", "ज्वेलरी"],
    "home_food": ["food", "cook", "tiffin", "biscuit", "cookie", "bakery", "bake", "bread", "chocolate", "namkeen",
                  "बिस्किट", "बिस्कीट", "बिस्कुट", "कुकी", "बेकरी", "ब्रेड", "चॉकलेट", "नमकीन", "खारी", "नानकटाई", "लोणचे",
                  "पापड", "चिवडा", "अचार", "मसाले", "जेवणाचे डबे", "snack", "sweet", "cake", "pickle", "masala", "khana", "खाद्य", "पदार्थ",
                  "जेवण", "खाना", "मिठाई", "फराळ", "मसाला", "केक", "स्वयंपाक"]
                 + [a for aliases in list(PRODUCTS.values())[:8] for a in aliases],
}
SECTOR_LABELS = {
    "home_food": {"en": "Food", "mr": "खाद्यपदार्थ", "hi": "खाना"},
    "clothing": {"en": "Clothes and tailoring", "mr": "कपडे आणि शिवणकाम", "hi": "कपड़े और सिलाई"},
    "beauty": {"en": "Beauty and mehendi", "mr": "ब्युटी आणि मेहंदी", "hi": "ब्यूटी और मेहंदी"},
    "crafts": {"en": "Handmade crafts and jewellery", "mr": "हस्तकला आणि दागिने", "hi": "हस्तशिल्प और गहने"},
    "other": {"en": "Something else", "mr": "इतर व्यवसाय", "hi": "कोई और काम"},
}


def detect_sector(raw: str | None) -> str | None:
    """The kind of business named in her words, or None. The earliest word wins, so
    "I sell sarees, and sometimes snacks" is clothing."""
    if not raw:
        return None
    text = raw.lower()
    best: tuple[int, str] | None = None
    for sector, words in SECTOR_WORDS.items():
        for w in words:
            # English words must stand alone ("dress" is not "address"); Devanagari words
            # are matched inside a word, because Marathi adds endings ("साड्यांचा").
            m = re.search(rf"\b{re.escape(w)}", text) if w.isascii() else re.search(re.escape(w), text)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), sector)
    return best[1] if best else None

CHANNELS = {
    "whatsapp": ["whatsapp", "व्हॉट्सअ‍ॅप", "व्हॉट्सॲप", "व्हाट्सएप", "व्हॉट्सएप"],
    "home_pickup": ["pickup", "pick up", "घरी येऊन घेऊन", "घर आकर ले"],  # not "घरून": "I make it at home" is not pickup
    "shop": ["shop", "दुकान"],
    "ecommerce": ["swiggy", "zomato", "amazon", "flipkart", "online app"],
    "events": ["mela", "exhibition", "जत्रा", "मेळा", "मेला"],
}

HOME_WORDS = ["from home", "at home", "home kitchen", "घरी", "घरून", "घरातून", "घर से", "घर पर"]
WEEK_WORDS = ["week", "आठवड्याला", "आठवड्यात", "हफ्ते", "हफ़्ते", "सप्ताह"]
MONTH_WORDS = ["month", "महिन्याला", "महिन्यात", "महीने", "महिना"]
UNIT_WORDS = ["pcs", "pieces", "piece", "नग", "पीस", "modak", "मोदक", "blouse", "ब्लाउज"]


def _find(text: str, table: dict[str, list[str]]) -> str | None:
    for key, aliases in table.items():
        if any(a in text for a in aliases):
            return key
    return None


def rule_based_extract(raw: str) -> dict:
    text = to_ascii_digits(raw).lower()
    out: dict = {
        "district": _find(text, MH_DISTRICTS),
        "product_summary": _find(text, PRODUCTS),
        "sector": detect_sector(text),
        "sells_from_home": True if any(w in text for w in HOME_WORDS) else None,
        "channels": [k for k, a in CHANNELS.items() if any(x in text for x in a)],
        "expected_monthly_units": None,
        "expected_annual_turnover_inr": None,
        "has_employees": None,
        "stage": None,
    }
    # Numbers are read one sentence at a time, so "50 a week. 60000 a year." never
    # pairs the 50 with "year" across the full stop.
    # Split on full stops (not decimal points) and on ", " between clauses.
    sentences = [x for x in re.split(r"[।!?\n]+|\.(?!\d)|,\s", text) if x and x.strip()]
    period = "|".join(map(re.escape, WEEK_WORDS + MONTH_WORDS))
    for sent in sentences:
        # "50 a week" / "50 modak per month"  or  "आठवड्याला 50" / "हफ्ते में 50"
        m = re.search(r"(\d{1,6})\s*(?:\S+\s+){0,2}?(" + period + ")", sent)
        m2 = re.search(r"(" + period + r")\s*(?:\S+\s+){0,2}?(\d{1,6})", sent)
        if m:
            n, unit = int(m.group(1)), m.group(2)
        elif m2:
            n, unit = int(m2.group(2)), m2.group(1)
        else:
            continue
        out["expected_monthly_units"] = n * 4 if unit in WEEK_WORDS else n
        break
    # Yearly sales: "60000 a year" / "वर्षाला 60000" / "साल में 1 लाख"
    year = "year|yearly|annual|वर्षाला|वर्षात|वर्षभरात|साल|सालाना"
    for sent in sentences:
        y = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(lakh|लाख|हजार|thousand)?\s*(?:\S+\s+){0,2}?(?:" + year + ")", sent) or re.search(
            r"(?:" + year + r")\s*(?:\S+\s+){0,2}?(\d[\d,]*(?:\.\d+)?)\s*(lakh|लाख|हजार|thousand)?", sent)
        if y:
            amount = float(y.group(1).replace(",", ""))
            mult = {"lakh": 100_000, "लाख": 100_000, "हजार": 1_000, "thousand": 1_000}.get(y.group(2) or "", 1)
            out["expected_annual_turnover_inr"] = int(amount * mult)
            break
    if any(w in text for w in ["no staff", "alone", "एकटी", "अकेली", "मी स्वतः"]):
        out["has_employees"] = False
    return out


FOLLOW_UPS = {
    "sector": {
        "en": "What kind of business is it: food, clothes, beauty work, crafts, or something else?",
        "mr": "हा कोणत्या प्रकारचा व्यवसाय आहे: खाद्यपदार्थ, कपडे, ब्युटी पार्लर, हस्तकला की इतर?",
        "hi": "यह किस तरह का काम है: खाना, कपड़े, ब्यूटी, हस्तशिल्प या कुछ और?",
    },
    "district": {
        "en": "Which district do you live in?",
        "mr": "तुम्ही कोणत्या जिल्ह्यात राहता?",
        "hi": "आप किस ज़िले में रहती हैं?",
    },
    "product_summary": {
        "en": "What do you make, or what are you good at? For example cooking, sewing, mehendi or craft work.",
        "mr": "तुम्ही काय बनवता, किंवा तुम्हाला काय चांगलं जमतं? उदा. स्वयंपाक, शिवणकाम, मेहंदी किंवा हस्तकला.",
        "hi": "आप क्या बनाती हैं, या आपको क्या अच्छा आता है? जैसे खाना बनाना, सिलाई, मेहंदी या हस्तशिल्प.",
    },
    "expected_monthly_units": {
        "en": "About how many pieces do you expect to sell in a month?",
        "mr": "महिन्याला साधारण किती नग विकण्याची अपेक्षा आहे?",
        "hi": "महीने में लगभग कितने पीस बेचने की उम्मीद है?",
    },
    "expected_annual_turnover_inr": {
        "en": "Roughly how much do you expect to sell in a year, in rupees?",
        "mr": "वर्षभरात साधारण किती रुपयांची विक्री अपेक्षित आहे?",
        "hi": "साल भर में लगभग कितने रुपये की बिक्री की उम्मीद है?",
    },
    "sells_from_home": {
        "en": "Will you work and sell from your home?",
        "mr": "तुम्ही घरूनच काम करून विकणार आहात का?",
        "hi": "क्या आप घर से ही काम करके बेचेंगी?",
    },
}
# Day one asks only what she makes and where she lives (the kind of business is worked out
# from her words, and asked only when they don't say). Pieces per month are asked in Numbers;
# yearly sales are never asked, the rules work them out (rules_engine.build_context).
REQUIRED_FIELDS = ["product_summary", "district", "sector"]


def local_name(value: str | None, table: dict[str, list[str]], lang: str) -> str | None:
    """English key -> the first Devanagari alias for mr/hi (e.g. Kolhapur -> कोल्हापूर)."""
    if not value or lang == "en":
        return value
    for alias in table.get(value, []):
        if not alias.isascii():
            return alias
    return value
