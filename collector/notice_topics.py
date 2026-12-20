"""Transparent headline rules. A match is a topic suggestion, not a publication decision."""
import unicodedata

RULES = {
    "Exam results": ("परीक्षाको नतिजा", "परीक्षाफल", "exam result"),
    "Public holiday": ("सार्वजनिक बिदा", "सार्वजनिक विदा", "public holiday"),
    "Scholarships": ("छात्रवृत्ति", "छात्रबृति", "छात्रवृति", "scholarship"),
    "Emergency assistance": ("emergency control room", "आपतकालीन सहायता"),
    "Sports": ("स्नुकर", "खेलकुद", "tournament"),
    "Welfare": ("पोषण भत्ता", "सामाजिक सुरक्षा भत्ता"),
    "Budget": ("बजेट", "budget"),
    "Elections": ("मतदाता", "निर्वाचन", "मतदान"),
    "Procurement": ("बोलपत्र", "tender"),
    "Recruitment": ("शिक्षक आवश्यकता", "सहजकर्ता पदको नतिजा","नयाँ भर्ना", "पदहरूको विज्ञापन", "दरखास्त आव्हान", "vacancy"),
}


def suggest_topic(title):
    normalized = unicodedata.normalize("NFC", " ".join(title.split())).casefold()
    hits = [(topic, phrase) for topic, terms in RULES.items()
            for phrase in terms if phrase in normalized]
    if len({topic for topic, _ in hits}) != 1 or any(word in normalized for word in ("रद्द", "स्थगित", "cancelled")):
        return "Review needed", ""
    return hits[0]
