from urllib.parse import parse_qs, quote_plus, urlparse

from src.browser import HumanBrowser
from src.parser import classify_domain, extract_location
from src.settings import Settings
from src.storage import LeadStore


def build_google_social_search_url(query: str, platform: str = "facebook") -> str:
    domain = {"facebook": "facebook.com"}[platform]
    return f"https://www.google.com/search?q={quote_plus(f'site:{domain} {query}')}"


def extract_facebook_profiles_from_google_links(links: list[dict], limit: int = 20) -> list[dict]:
    profiles = []
    seen = set()

    for link in links:
        href = _unwrap_google_url(str(link.get("href", "")))
        if not _is_valid_facebook_profile_url(href):
            continue
        href = _normalize_profile_url(href)

        name = _clean_google_result_name(str(link.get("text", "")))
        if not name:
            continue

        key = href.casefold()
        if key in seen:
            continue

        seen.add(key)
        profiles.append({"name": name, "profile_url": href})
        if len(profiles) >= limit:
            break

    return profiles


async def discover_social_candidates_with_page(
    page,
    store: LeadStore,
    query: str,
    platform: str = "facebook",
    candidate_type: str = "physical_pme",
    limit: int = 20,
) -> dict:
    url = build_google_social_search_url(query, platform=platform)
    try:
        store.log_action(platform, "discover_social_search", url, "started")
        await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        await page.wait_for_timeout(8_000)
        links = await page.locator("a").evaluate_all(
            """
            elements => elements.map(element => ({
                text: element.innerText || '',
                href: element.href || ''
            }))
            """
        )
        profiles = extract_facebook_profiles_from_google_links(links, limit=limit)
        saved = 0
        for profile in profiles:
            context = f"{profile['name']} {query}"
            saved += int(
                store.save_candidate(
                    {
                        "source": "google_social_search",
                        "candidate_type": candidate_type,
                        "name": profile["name"],
                        "activity_domain": classify_domain(context),
                        "location": extract_location(context),
                        "profile_url": profile["profile_url"],
                        "source_url": url,
                        "priority": 75,
                    }
                )
            )
        return {"query": query, "found": len(profiles), "saved": saved}
    except Exception as exc:
        store.save_error("google_social_search_failed", str(exc), platform=platform, profile_url=url)
        return {"query": query, "found": 0, "saved": 0, "error": str(exc)}


async def discover_social_candidates(
    settings: Settings,
    store: LeadStore,
    query: str,
    platform: str = "facebook",
    candidate_type: str = "physical_pme",
    limit: int = 20,
) -> dict:
    browser = HumanBrowser(settings)
    context = await browser.start()
    try:
        page = await context.new_page()
        return await discover_social_candidates_with_page(
            page=page,
            store=store,
            query=query,
            platform=platform,
            candidate_type=candidate_type,
            limit=limit,
        )
    finally:
        await browser.stop()


def _unwrap_google_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.netloc.endswith("google.com") and parsed.path == "/url":
        values = parse_qs(parsed.query).get("q")
        if values:
            return values[0].split("&")[0]
    return url.split("&")[0]


def _is_valid_facebook_profile_url(url: str) -> bool:
    parsed = urlparse(url)
    if not parsed.netloc.endswith("facebook.com"):
        return False

    blocked_paths = (
        "/login",
        "/share",
        "/sharer",
        "/search",
        "/groups",
        "/watch",
        "/marketplace",
        "/help",
        "/privacy",
        "/policies",
    )
    return not any(parsed.path.startswith(path) for path in blocked_paths)


def _normalize_profile_url(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")


def _clean_google_result_name(text: str) -> str | None:
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if not first_line:
        return None

    name = first_line.replace("| Facebook", "").replace("- Facebook", "").strip()
    if not name or name.casefold() in {"facebook", "log in", "se connecter"}:
        return None
    return name
