from urllib.parse import quote_plus

from src.browser import HumanBrowser
from src.parser import classify_domain, extract_location
from src.settings import Settings
from src.storage import LeadStore


NOISE_MARKERS = (
    "resultats de recherche",
    "résultats de recherche",
    "resultats de la recherche",
    "résultats de la recherche",
    "trouver vos ami",
    "pages",
    "facebook",
    "accueil",
    "reels",
    "ami(e)s",
    "amis",
    "groupes",
    "tous",
    "evenements",
    "évènements",
    "sponsorise",
    "sponsorisé",
    "publications",
    "personnes",
    "photos",
    "videos",
    "vidéos",
    "marketplace",
    "rechercher",
    "voir plus",
    "page ·",
    "groupe prive",
    "groupe privé",
    "followers",
    "abonnes",
    "abonnés",
    "j'aime",
    "suggestion",
    "filtre",
    "discussion",
    "discussions",
    "notification",
    "notifications",
    "non lues",
)


def build_facebook_search_url(query: str) -> str:
    return f"https://www.facebook.com/search/pages/?q={quote_plus(query)}"


def facebook_ecommerce_queries_from_config(config: dict) -> list[str]:
    return list(config.get("discovery", {}).get("ecommerce", {}).get("queries", []))


def extract_candidate_names(text: str, limit: int = 20) -> list[str]:
    names = []
    seen = set()

    for raw_line in text.splitlines():
        line = " ".join(raw_line.strip().split())
        if not _looks_like_candidate_name(line):
            continue

        key = line.casefold()
        if key in seen:
            continue

        seen.add(key)
        names.append(line)
        if len(names) >= limit:
            break

    return names


def extract_candidate_names_from_links(links: list[dict], limit: int = 20) -> list[str]:
    return [
        profile["name"]
        for profile in extract_candidate_profiles_from_links(links, limit=limit)
    ]


def extract_candidate_profiles_from_links(links: list[dict], limit: int = 20) -> list[dict]:
    names = []
    seen = set()

    for link in links:
        text = _clean_link_text(str(link.get("text", "")))
        href = str(link.get("href", ""))
        if not _looks_like_candidate_href(href):
            continue
        if not _looks_like_candidate_name(text):
            continue

        key = text.casefold()
        if key in seen:
            continue

        seen.add(key)
        names.append({"name": text, "profile_url": href})
        if len(names) >= limit:
            break

    return names


def candidate_from_name(
    name: str,
    query: str,
    source_url: str,
    profile_url: str | None = None,
    candidate_type: str = "ecommerce",
) -> dict:
    context = f"{name} {query}"
    priority = 75 if candidate_type == "physical_pme" else 65
    location = extract_location(name) or extract_location(query)
    return {
        "source": "facebook_search",
        "candidate_type": candidate_type,
        "name": name,
        "activity_domain": classify_domain(context),
        "location": location,
        "profile_url": profile_url,
        "source_url": source_url,
        "priority": priority,
    }


async def discover_facebook_candidates_with_page(
    page,
    store: LeadStore,
    query: str,
    limit: int = 20,
    candidate_type: str = "ecommerce",
) -> dict:
    url = build_facebook_search_url(query)
    try:
        store.log_action("facebook", "discover_search", url, "started")
        await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        await page.wait_for_timeout(20_000)
        for _ in range(2):
            await page.mouse.wheel(0, 1200)
            await page.wait_for_timeout(3_000)
        links = await page.locator("a").evaluate_all(
            """
            elements => elements.map(element => ({
                text: element.innerText || element.getAttribute('aria-label') || '',
                href: element.href || ''
            }))
            """
        )
        text = await page.locator("body").inner_text(timeout=20_000)
        profiles = extract_candidate_profiles_from_links(links, limit=limit)
        if not profiles:
            profiles = [
                {"name": name, "profile_url": None}
                for name in extract_candidate_names(text, limit=limit)
            ]
        saved = sum(
            1
            for profile in profiles
            if store.save_candidate(
                candidate_from_name(
                    profile["name"],
                    query,
                    url,
                    profile_url=profile.get("profile_url"),
                    candidate_type=candidate_type,
                )
            )
        )
        return {"query": query, "found": len(profiles), "saved": saved}
    except Exception as exc:
        store.save_error("facebook_search_failed", str(exc), platform="facebook", profile_url=url)
        return {"query": query, "found": 0, "saved": 0, "error": str(exc)}


async def discover_facebook_candidates(
    settings: Settings,
    store: LeadStore,
    query: str,
    limit: int = 20,
    candidate_type: str = "ecommerce",
) -> dict:
    browser = HumanBrowser(settings)
    context = await browser.start()
    try:
        page = await context.new_page()
        return await discover_facebook_candidates_with_page(
            page,
            store,
            query,
            limit,
            candidate_type=candidate_type,
        )
    finally:
        await browser.stop()


def _looks_like_candidate_name(line: str) -> bool:
    if len(line) < 3 or len(line) > 80:
        return False

    normalized = _normalize(line)
    if any(marker in normalized for marker in NOISE_MARKERS):
        return False

    if normalized.isdigit():
        return False

    if "http://" in normalized or "https://" in normalized:
        return False

    return any(char.isalpha() for char in line)


def _looks_like_candidate_href(href: str) -> bool:
    normalized = href.casefold()
    if "facebook.com" not in normalized or "l.facebook.com/l.php" in normalized:
        return False

    blocked_parts = (
        "/search/",
        "/friends",
        "/notifications",
        "/messages",
        "/marketplace",
        "/watch",
        "/stories/",
        "/groups/feed",
        "/login",
        "/help",
        "/settings",
        "/ads/",
    )
    return not any(part in normalized for part in blocked_parts)


def _clean_link_text(value: str) -> str:
    text = " ".join(value.strip().split())
    normalized = _normalize(text)
    prefix = "photo de profil de "
    if normalized.startswith(prefix):
        text = text[len(prefix) :]
        normalized = _normalize(text)
    story_suffix = ", voir la story"
    if normalized.endswith(story_suffix):
        return text[: -len(story_suffix)]
    return text


def _normalize(value: str) -> str:
    return (
        value.casefold()
        .replace("é", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace("à", "a")
        .replace("ç", "c")
    )
