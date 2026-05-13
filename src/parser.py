import re

import phonenumbers


WHATSAPP_URL_PATTERNS = [
    r"wa\.me/(\+?\d{8,15})",
    r"api\.whatsapp\.com/send\?phone=(\+?\d{8,15})",
]

PHONE_PATTERNS = [
    r"\+225[\s.\-]?\d{2}[\s.\-]?\d{2}[\s.\-]?\d{2}[\s.\-]?\d{2}[\s.\-]?\d{2}",
    r"(?:01|05|07)[\s.\-]?\d{2}[\s.\-]?\d{2}[\s.\-]?\d{2}[\s.\-]?\d{2}",
]

WHATSAPP_KEYWORDS = ("whatsapp", "whats app", "wsp", "wa")

DOMAIN_KEYWORDS = {
    "beaute": [
        "coiffure",
        "salon",
        "beaute",
        "beauty",
        "manucure",
        "ongles",
        "maquillage",
        "makeup",
        "esthetique",
        "spa",
        "barber",
        "barbier",
        "extension",
        "tresse",
        "perruque",
    ],
    "restauration": [
        "restaurant",
        "resto",
        "food",
        "cuisine",
        "chef",
        "plat",
        "snack",
        "pizzeria",
        "grill",
        "bar",
        "cafe",
    ],
    "patisserie": [
        "patisserie",
        "gateau",
        "cake",
        "boulangerie",
        "viennoiserie",
        "dessert",
    ],
    "mode": [
        "mode",
        "fashion",
        "boutique",
        "vetement",
        "tenue",
        "robe",
        "couture",
        "tailleur",
        "styliste",
        "designer",
        "pagne",
    ],
    "cosmetique": ["cosmetique", "creme", "savon", "huile", "parfum", "soin"],
    "immobilier": ["immobilier", "immo", "location", "appartement", "terrain"],
    "auto": ["garage", "mecanique", "auto", "voiture", "vehicule"],
    "service": ["service", "consulting", "agence", "marketing", "digital", "web"],
    "education": ["formation", "cours", "ecole", "coaching"],
    "evenementiel": ["evenement", "wedding", "mariage", "decoration", "traiteur"],
    "sante": ["pharmacie", "sante", "medical", "clinique", "docteur"],
    "tech": ["informatique", "tech", "ordinateur", "telephone", "reparation"],
}

CI_CITIES = [
    "abidjan",
    "cocody",
    "yopougon",
    "plateau",
    "marcory",
    "treichville",
    "adjame",
    "abobo",
    "koumassi",
    "port-bouet",
    "port bouet",
    "bouake",
    "yamoussoukro",
    "san pedro",
    "san-pedro",
    "korhogo",
    "daloa",
    "gagnoa",
    "man",
    "divo",
    "anyama",
    "bingerville",
    "grand-bassam",
    "grand bassam",
    "dabou",
    "agboville",
    "abengourou",
    "riviera",
    "angre",
    "deux plateaux",
    "ii plateaux",
]


def extract_whatsapp(text: str, default_country: str = "CI") -> str | None:
    if not text:
        return None

    normalized_text = _strip_accents(text)
    lower_text = normalized_text.lower()

    for pattern in WHATSAPP_URL_PATTERNS:
        match = re.search(pattern, lower_text)
        if match:
            phone = _normalize_phone(match.group(1), default_country)
            if phone:
                return phone

    for pattern in PHONE_PATTERNS:
        match = re.search(pattern, normalized_text)
        if match:
            phone = _normalize_phone(match.group(0), default_country)
            if phone:
                return phone

    phone = extract_phone(text, default_country=default_country)
    if phone:
        return phone

    if any(keyword in lower_text for keyword in WHATSAPP_KEYWORDS):
        match = re.search(r"\+?\d[\d\s.\-()]{7,20}", normalized_text)
        if match:
            return _normalize_phone(match.group(0), default_country)

    return None


def extract_phone(text: str, default_country: str = "CI") -> str | None:
    if not text:
        return None

    normalized_text = _strip_accents(text)
    for match in phonenumbers.PhoneNumberMatcher(normalized_text, default_country):
        if phonenumbers.is_valid_number(match.number):
            return phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.E164)

    return None


def parse_followers(text: str) -> int | None:
    if not text:
        return None

    normalized = _strip_accents(text).lower().replace(",", ".")
    social_marker = r"(?:followers?|abonnes?|abonne|j'aime|mentions? j'aime)"
    match = re.search(
        rf"(\d+(?:\.\d+)?)\s*(k|m|b|mille|million)\b[^\n]{{0,40}}{social_marker}",
        normalized,
    )
    if not match:
        match = re.search(
            rf"{social_marker}[^\n]{{0,40}}(\d+(?:\.\d+)?)\s*(k|m|b|mille|million)\b",
            normalized,
        )
    if match:
        value = float(match.group(1))
        suffix = match.group(2)
        multipliers = {
            "k": 1_000,
            "mille": 1_000,
            "m": 1_000_000,
            "million": 1_000_000,
            "b": 1_000_000_000,
        }
        return int(value * multipliers[suffix])

    if not any(marker in normalized for marker in ("abonne", "abonnes", "followers", "j'aime")):
        return None

    compact = normalized.replace(" ", "")
    match = re.search(r"\d+", compact)
    if match:
        return int(match.group(0))

    return None


def classify_domain(text: str) -> str | None:
    if not text:
        return None

    lower_text = _strip_accents(text).lower()
    scores = {
        domain: sum(1 for keyword in keywords if keyword in lower_text)
        for domain, keywords in DOMAIN_KEYWORDS.items()
    }
    scores = {domain: score for domain, score in scores.items() if score > 0}

    if not scores:
        return None

    return max(scores, key=scores.get)


def extract_location(text: str) -> str | None:
    if not text:
        return None

    lower_text = _strip_accents(text).lower()
    for city in CI_CITIES:
        if city in lower_text:
            return city.title()
    return None


def _normalize_phone(raw: str, country: str = "CI") -> str | None:
    cleaned = re.sub(r"[\s.\-()]", "", raw)
    if cleaned.startswith("225") and not cleaned.startswith("+"):
        cleaned = f"+{cleaned}"

    try:
        parsed = phonenumbers.parse(cleaned, None if cleaned.startswith("+") else country)
    except phonenumbers.NumberParseException:
        return None

    if not phonenumbers.is_valid_number(parsed):
        return None

    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def _strip_accents(value: str) -> str:
    return (
        value.replace("é", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace("à", "a")
        .replace("ç", "c")
        .replace("ô", "o")
        .replace("ù", "u")
        .replace("ï", "i")
    )
