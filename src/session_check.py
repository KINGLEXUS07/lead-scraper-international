LOGIN_MARKERS = {
    "instagram": (
        "connectez-vous",
        "log in",
        "accounts/login",
    ),
    "facebook": (
        "se connecter",
        "log in",
        "login",
    ),
}

LOGGED_IN_MARKERS = {
    "instagram": (
        "accueil",
        "rechercher",
        "explorer",
        "reels",
        "messages",
        "notifications",
        "creer",
        "profil",
    ),
    "facebook": (
        "accueil",
        "amis",
        "marketplace",
        "groupes",
        "menu",
        "notifications",
        "fil",
        "story",
    ),
}

BLOCK_MARKERS = (
    "checkpoint",
    "vérifier votre identité",
    "verifier votre identite",
    "verify your identity",
    "challenge",
    "challenge required",
    "captcha",
    "suspicious activity",
)


def detect_session_state(platform: str, url: str, text: str) -> str:
    normalized_url = url.lower()
    normalized_text = _normalize(text)
    haystack = f"{normalized_url}\n{normalized_text}"

    if any(marker in haystack for marker in BLOCK_MARKERS):
        return "blocked"

    if any(marker in haystack for marker in LOGIN_MARKERS.get(platform, ())):
        return "login_required"

    logged_markers = LOGGED_IN_MARKERS.get(platform, ())
    hits = sum(1 for marker in logged_markers if marker in haystack)
    if platform == "instagram" and {"messages", "notifications"}.issubset(set(logged_markers) & {marker for marker in logged_markers if marker in haystack}):
        return "logged_in"
    if hits >= 3:
        return "logged_in"

    return "unknown"


def _normalize(value: str) -> str:
    return (
        value.lower()
        .replace("é", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace("à", "a")
        .replace("ç", "c")
    )
