import re

from src.browser import HumanBrowser
from src.parser import classify_domain, extract_location, extract_whatsapp, parse_followers
from src.settings import Settings
from src.storage import LeadStore


STRONG_CONTACT_MARKERS = (
    "whatsapp",
    "whats app",
    "wa.me",
    "api.whatsapp.com",
    "telephone",
    "téléphone",
    "appel",
    "call",
)

CONTACT_MARKERS = (
    "a propos",
    "à propos",
    "about",
    "bio",
    "intro",
    "contact",
    "whatsapp",
    "whats app",
    "wa.me",
    "api.whatsapp.com",
    "telephone",
    "téléphone",
    "appel",
    "call",
    "followers",
    "abonnes",
    "abonnés",
    "j'aime",
    "likes",
)

TIMELINE_LINE_RE = re.compile(r"^\d+\s*(min|h|j|sem|mois|ans?)\b", re.IGNORECASE)

FEED_NOISE_MARKERS = (
    "commentaires",
    "partager",
    "j'aime commenter",
    "voir plus de commentaires",
    "publication récente",
    "reels",
    "photos",
    "videos",
    "vidéos",
    "accueil",
    "publications",
)


def extract_facebook_contact_text(text: str, header_lines: int = 12, max_lines: int = 80) -> str:
    if not text:
        return ""

    selected = []
    seen = set()
    meaningful_index = 0

    for raw_line in text.splitlines():
        line = " ".join(raw_line.strip().split())
        if not line:
            continue

        normalized = line.casefold()
        is_header = meaningful_index < header_lines
        meaningful_index += 1
        has_contact_marker = any(marker in normalized for marker in CONTACT_MARKERS)
        has_strong_contact_marker = any(marker in normalized for marker in STRONG_CONTACT_MARKERS)
        is_noise = any(marker in normalized for marker in FEED_NOISE_MARKERS)
        is_timeline_line = TIMELINE_LINE_RE.search(line) is not None

        if (is_noise or is_timeline_line) and not has_strong_contact_marker:
            continue
        if not is_header and not has_contact_marker:
            continue

        key = normalized
        if key in seen:
            continue

        seen.add(key)
        selected.append(line)
        if len(selected) >= max_lines:
            break

    return "\n".join(selected) if selected else text


def build_facebook_lead(candidate: dict, text: str) -> dict:
    contact_text = extract_facebook_contact_text(text)
    whatsapp = extract_whatsapp(contact_text) or extract_whatsapp(text)
    return {
        "platform": "facebook",
        "profile_url": candidate["profile_url"],
        "pme_name": candidate.get("name"),
        "whatsapp": whatsapp,
        "activity_domain": classify_domain(contact_text) or classify_domain(text),
        "location": extract_location(contact_text) or extract_location(text),
        "followers": parse_followers(contact_text) or parse_followers(text),
        "bio": contact_text,
        "scrape_status": "ok",
    }


async def enrich_facebook_candidate_with_page(
    page,
    store: LeadStore,
    candidate: dict,
    fast: bool = False,
) -> dict:
    candidate_id = candidate.get("id")
    profile_url = candidate.get("profile_url")
    if not profile_url:
        if candidate_id:
            store.mark_candidate_status(candidate_id, "missing_profile_url")
        return {"candidate_id": candidate_id, "status": "missing_profile_url", "saved": False}

    try:
        store.log_action("facebook", "enrich_profile", profile_url, "started")
        await page.goto(profile_url, wait_until="domcontentloaded", timeout=60_000)
        await page.wait_for_timeout(2_500 if fast else 15_000)
        text = await page.locator("body").inner_text(timeout=5_000 if fast else 20_000)
        lead = build_facebook_lead(candidate, text)
        if not lead["whatsapp"]:
            store.mark_candidate_status(candidate_id, "no_whatsapp")
            return {"candidate_id": candidate_id, "status": "no_whatsapp", "saved": False}

        saved = store.save_lead(lead)
        store.mark_candidate_status(candidate_id, "enriched")
        return {"candidate_id": candidate_id, "status": "enriched", "saved": saved}
    except Exception as exc:
        store.save_error("facebook_enrich_failed", str(exc), platform="facebook", profile_url=profile_url)
        if candidate_id:
            store.mark_candidate_status(candidate_id, "failed")
        return {"candidate_id": candidate_id, "status": "failed", "saved": False, "error": str(exc)}


async def enrich_facebook_candidates(
    settings: Settings,
    store: LeadStore,
    limit: int = 3,
    fast: bool = False,
) -> list[dict]:
    candidates = select_enrichable_facebook_candidates(store, limit=limit)
    if not candidates:
        return []
    browser = HumanBrowser(settings)
    context = await browser.start()
    try:
        results = []
        for candidate in candidates:
            page = await context.new_page()
            results.append(await enrich_facebook_candidate_with_page(page, store, candidate, fast=fast))
        return results
    finally:
        await browser.stop()


def select_enrichable_facebook_candidates(store: LeadStore, limit: int = 3) -> list[dict]:
    candidates = []
    for candidate in store.next_candidates(source="facebook_search", limit=limit * 10):
        if candidate.get("profile_url"):
            candidates.append(candidate)
        if len(candidates) >= limit:
            break
    return candidates
