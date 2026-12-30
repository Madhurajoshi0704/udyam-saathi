"""Reading a practice answer without a model: the keyless stand-in, and the fallback when
the model fails. It spots points by simple words; the interview works the same either way.
"""
import re
from decimal import Decimal

from app.services.costing_rules import WORDS, _words_to_digits
from app.services.indian_numbers import extract_numbers, to_ascii_digits

# Spoken numbers the costs reader does not need but loan talk does.
MORE_WORDS = {
    "अकरा": "11", "बारा": "12", "तेरा": "13", "चौदा": "14", "पंधरा": "15", "सोळा": "16", "सतरा": "17", "अठरा": "18", "एकोणीस": "19",
    "पंचेचाळीस": "45", "पंचावन्न": "55", "ग्यारह": "11", "तेरह": "13", "चौदह": "14", "सोलह": "16", "सत्रह": "17", "अठारह": "18", "उन्नीस": "19",
    "पंचवीस": "25", "पस्तीस": "35", "पंचाहत्तर": "75", "दोनशे": "200", "पाचशे": "500",
    "बारह": "12", "पंद्रह": "15", "पच्चीस": "25", "पैंतीस": "35", "पचहत्तर": "75",
    "two": "2", "three": "3", "four": "4", "five": "5", "ten": "10", "fifteen": "15", "twenty": "20", "twenty-five": "25",
    "thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "seventy": "70", "eighty": "80", "ninety": "90",
}
ONE = re.compile(r"(?:\b(?:one|a)|एक)\s+(?=(?:lakh|lac|thousand|लाख|हजार|हज़ार))", re.IGNORECASE)

NUMBER_POINT = {"loan": "amount", "demand": "count", "own": "own_money"}
KEYWORDS: dict[str, list[str]] = {
    "who": ["customer", "neighbour", "neighbor", "women", "ladies", "office", "shop", "school", "society", "whatsapp", "relative", "friend", "student",
            "ग्राहक", "शेजार", "महिला", "बायका", "ऑफिस", "दुकान", "शाळा", "सोसायटी", "व्हॉट्स", "नातेवाईक", "मैत्रिणी", "पड़ोस", "औरत", "दफ़्तर", "दफ्तर", "स्कूल", "व्हाट्स", "रिश्तेदार", "सहेली"],
    "use": ["for ", "buy", "purchase", "साठी", "घेण", "घ्याय", "विकत", "के लिए", "ख़रीद", "खरीद", "लेना है", "लेनी है"],
    "proof": ["show", "list", "whatsapp", "message", "bill", "notebook", "diary", "photo", "record", "यादी", "वही", "मेसेज", "व्हॉट्स", "बिल", "दाखव", "नोंद", "फोटो",
              "सूची", "मैसेज", "व्हाट्स", "दिखा", "कॉपी", "डायरी", "फ़ोटो", "रिकॉर्ड"],
    "cost": ["cost", "spend", "expense", "खर्च", "ख़र्च", "लागत", "लगते", "लागतात"],
    "keep": ["profit", "keep", "left", "earn", "नफा", "उर", "राहत", "मिळत", "मुनाफ़ा", "मुनाफा", "बच", "कमाई"],
    "plan": ["saving", "saved", "save", "aside", "other income", "salary", "husband", "reduce", "more orders", "job", "बचत", "साठव", "शिल्लक", "बाजूला", "पगार", "नवर", "नोकरी", "कमी कर", "जास्त ऑर्डर",
             "बचा", "जमा", "तनख़्वाह", "तनख्वाह", "पति", "नौकरी", "कम कर", "अलग रख", "ज़्यादा ऑर्डर"],
}
NOTHING = ["nothing", "no money", "काही नाही", "काहीच नाही", "पैसे नाहीत", "कुछ नहीं", "पैसे नहीं"]
NO_LOAN = ["no loan", "not want a loan", "don't want a loan", "don't need a loan", "do not need a loan", "don't need any loan", "कर्ज नको", "कर्जाची गरज नाही",
           "लोन नको", "लोनची गरज नाही", "लोन नहीं चाहिए", "कर्ज़ नहीं चाहिए", "क़र्ज़ नहीं चाहिए", "लोन की ज़रूरत नहीं", "लोन की जरूरत नहीं"]


def numbers_said(text: str) -> list[Decimal]:
    """Every number in her words: "50 हजार", "पन्नास हजार" and "50,000" are all 50000."""
    text = ONE.sub("1 ", to_ascii_digits(text))
    text = " ".join(MORE_WORDS.get(w.lower(), w) if w not in WORDS else w for w in re.sub(r"([,;।?!])", r" \1 ", _keep_commas(text)).split())
    return [abs(n) for n in extract_numbers(_words_to_digits(text))]


def _keep_commas(text: str) -> str:
    # 50,000 -> 50000, so splitting punctuation from words cannot break a number.
    return re.sub(r"(?<=\d),(?=\d)", "", text)


def rule_based_interview(question_id: str, points: list[str], text: str) -> dict:
    low = text.lower()
    nums = numbers_said(text)
    covered = []
    for p in points:
        if p == "what":
            hit = len(low.split()) >= 3
        elif p == NUMBER_POINT.get(question_id):
            hit = bool(nums) or (p == "own_money" and any(w in low for w in NOTHING))
        elif p in ("cost", "keep"):
            hit = bool(nums) and any(w in low for w in KEYWORDS[p])
        else:
            hit = any(w in low for w in KEYWORDS[p])
        if hit:
            covered.append(p)
    return {
        "covered": covered,
        "amount_inr": str(max(nums)) if question_id == "loan" and nums else "",
        "no_loan": any(w in low for w in NO_LOAN),
        "asked_officer": "?" in text,
        "follow_up": "",
    }
