"""Guess a hospital's specialty from its name.

Used by the seed command (on every deploy) and by scripts/fetch_osm_hospitals.py.
"""
import re

# Many specialist clinics are mapped as "hospital" with no specialty tag, so the
# name is used too (English, romanized Nepali, Devanagari).
NAME_HINTS = [
    (r"dental|dentist|teeth|\bdanta|दन्त|दाँत", "Dentistry"),
    (r"\beye\b|netra|nayan|ophthalm|vision|नेत्र|आँखा", "Ophthalmology"),
    (r"maternity|prasuti|birthing|women'?s|gyn(a)?ec|fertility|ivf|प्रसूति", "Gynecology"),
    (r"child|kanti|pa?ediatric|\bbal\b|बाल", "Pediatrics"),
    (r"heart|cardi|\bmutu|मुटु", "Cardiology"),
    (r"cancer|oncolog|tumou?r|क्यान्सर", "Oncology"),
    (r"kidney|nephro|dialysis|urolog|mirgaula|मृगौला", "Nephrology"),
    (r"mental|psychiatr|manasik|मानसिक", "Psychiatry"),
    (r"ortho|bone|spin(e|al)|trauma|fracture|haad", "Orthopedics"),
    (r"\bskin\b|derma", "Dermatology"),
    (r"neuro|brain", "Neurology"),
    (r"\bent\b|ear,? nose|e\.n\.t", "ENT"),
    (r"chest|lung|pulmon|tb\b|tuberculosis", "Pulmonology"),
    (r"gastro|liver|digest", "Gastroenterology"),
]


def specialties_from_name(name):
    name = (name or "").lower()
    return [cat for pattern, cat in NAME_HINTS if re.search(pattern, name)]
