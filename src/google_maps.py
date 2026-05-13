from urllib.parse import quote_plus
import re

from src.browser import HumanBrowser
from src.parser import classify_domain, extract_location, extract_phone, extract_whatsapp
from src.settings import Settings
from src.storage import LeadStore


NOISE_MARKERS = (
    "google maps",
    "webpage not available",
    "the webpage could not be loaded",
    "resultats",
    "résultats",
    "itineraire",
    "itinéraires",
    "partager",
    "enregistrer",
    "site web",
    "appeler",
    "ferme",
    "fermé",
    "ouvert",
    "etoiles",
    "étoiles",
    "avis",
    "salon de coiffure",
    "plus",
    "moins",
    "accessibilite",
    "accessibilité",
    "conditions",
    "confidentialite",
    "confidentialité",
)


def build_google_maps_search_url(query: str) -> str:
    return f"https://www.google.com/maps/search/{quote_plus(query)}"


def google_maps_queries_from_config(config: dict) -> list[str]:
    maps_config = config.get("google_maps", {})
    sectors = maps_config.get("sectors") or []
    zones = maps_config.get("zones") or []
    if sectors and zones:
        return [f"{sector} {zone}" for zone in zones for sector in sectors]
    return list(config.get("discovery", {}).get("physical_pme", {}).get("queries", []))


def google_maps_query_meta(query: str, config: dict) -> dict:
    maps_config = config.get("google_maps", {})
    sectors = list(maps_config.get("sectors") or [])
    zones = list(maps_config.get("zones") or [])
    normalized = _normalize(query)
    sector = next((item for item in sectors if _normalize(item) in normalized), None)
    zone = next((item for item in zones if _normalize(item) in normalized), None)
    return {"sector": sector or classify_domain(query), "zone": zone or extract_location(query)}


def extract_place_names(text: str, limit: int = 20) -> list[str]:
    names = []
    seen = set()

    for raw_line in text.splitlines():
        line = " ".join(raw_line.strip().split())
        if not _looks_like_place_name(line):
            continue

        key = line.casefold()
        if key in seen:
            continue

        seen.add(key)
        names.append(line)
        if len(names) >= limit:
            break

    return names


def extract_places_from_links(links: list[dict], limit: int = 20) -> list[dict]:
    places = []
    seen = set()

    for link in links:
        href = str(link.get("href", "")).split("&")[0]
        name = " ".join(str(link.get("text", "")).strip().split())
        if "/maps/place/" not in href:
            continue
        if not _looks_like_place_name(name):
            continue

        key = name.casefold()
        if key in seen:
            continue

        seen.add(key)
        places.append({"name": name, "profile_url": href})
        if len(places) >= limit:
            break

    return places


def candidate_from_place(
    name: str,
    query: str,
    source_url: str,
    profile_url: str | None = None,
) -> dict:
    context = f"{name} {query}"
    location = extract_location(name) or extract_location(query)
    return {
        "source": "google_maps",
        "candidate_type": "physical_pme",
        "name": name,
        "activity_domain": classify_domain(context),
        "location": location,
        "profile_url": profile_url,
        "source_url": source_url,
        "priority": 80,
    }


def extract_rating(text: str) -> float | None:
    match = re.search(r"([1-5](?:[,.]\d)?)\s*(?:étoiles|etoiles|stars?)", text, re.IGNORECASE)
    if not match:
        match = re.search(r"\b([1-5][,.]\d)\b", text)
    if not match:
        return None
    return float(match.group(1).replace(",", "."))


def extract_review_count(text: str) -> int | None:
    patterns = (
        r"([\d\s.,]+)\s*(?:avis|reviews?)",
        r"\(([\d\s.,]+)\)",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            continue
        digits = re.sub(r"\D", "", match.group(1))
        if digits:
            return int(digits)
    return None


def extract_business_phone(text: str, default_country: str = "CI") -> str | None:
    return extract_whatsapp(text, default_country=default_country) or extract_phone(
        text,
        default_country=default_country,
    )


def extract_website_from_links(links: list[dict]) -> str | None:
    blocked_hosts = (
        "google.",
        "gstatic.",
        "facebook.com",
        "instagram.com",
        "tiktok.com",
        "youtube.com",
        "wa.me",
        "whatsapp.com",
    )
    for link in links:
        href = str(link.get("href") or "")
        if not href.startswith(("http://", "https://")):
            continue
        normalized = href.casefold()
        if any(host in normalized for host in blocked_hosts):
            continue
        return href.split("?")[0]
    return None


def extract_address(text: str, markers: list[str] | None = None) -> str | None:
    lines = [" ".join(line.strip().split()) for line in text.splitlines()]
    markers = markers or [
        "abidjan",
        "cocody",
        "marcory",
        "yopougon",
        "plateau",
        "riviera",
        "angré",
        "angre",
        "paris",
        "lyon",
        "marseille",
        "bruxelles",
        "geneve",
        "lausanne",
        "montreal",
        "quebec",
        "dubai",
        "london",
        "new york",
        "toronto",
    ]
    for line in lines:
        normalized = _normalize(line)
        if 8 <= len(line) <= 140 and any(marker in normalized for marker in markers):
            if not any(noise in normalized for noise in NOISE_MARKERS):
                return line
    return None


def popularity_score(rating: float | None, review_count: int | None) -> int:
    rating_points = int((rating or 0) * 20)
    review_points = min(int(review_count or 0), 500)
    return rating_points + review_points


def business_from_maps_detail(
    *,
    name: str,
    query: str,
    maps_url: str,
    text: str,
    links: list[dict],
    sector: str | None = None,
    zone: str | None = None,
    default_country: str = "CI",
) -> dict:
    context = f"{name} {query} {text[:500]}"
    rating = extract_rating(text)
    reviews = extract_review_count(text)
    detected_zone = zone or extract_location(context)
    detected_sector = sector or classify_domain(context)
    return {
        "name": name,
        "sector": detected_sector,
        "zone": detected_zone,
        "category": detected_sector,
        "address": extract_address(text, markers=[zone] if zone else None),
        "phone": extract_business_phone(text, default_country=default_country),
        "website": extract_website_from_links(links),
        "rating": rating,
        "review_count": reviews,
        "maps_url": maps_url,
        "search_query": query,
        "popularity_score": popularity_score(rating, reviews),
        "raw_text": text[:5000],
        "status": "collected",
    }


async def discover_google_maps_candidates_with_page(
    page,
    store: LeadStore,
    query: str,
    limit: int = 20,
) -> dict:
    url = build_google_maps_search_url(query)
    try:
        store.log_action("google_maps", "discover_search", url, "started")
        places = await collect_google_maps_places_with_page(page, query, limit)
        saved = sum(
            1
            for place in places
            if store.save_candidate(
                candidate_from_place(
                    place["name"],
                    query,
                    url,
                    profile_url=place.get("profile_url"),
                )
            )
        )
        return {"query": query, "found": len(places), "saved": saved}
    except Exception as exc:
        store.save_error("google_maps_search_failed", str(exc), platform="google_maps", profile_url=url)
        return {"query": query, "found": 0, "saved": 0, "error": str(exc)}


async def collect_google_maps_places_with_page(page, query: str, limit: int = 20) -> list[dict]:
    url = build_google_maps_search_url(query)
    await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    await page.wait_for_timeout(15_000)
    for _ in range(2):
        await page.mouse.wheel(0, 1200)
        await page.wait_for_timeout(2_000)
    links = await page.locator("a").evaluate_all(
        """
        elements => elements.map(element => ({
            text: element.innerText || element.getAttribute('aria-label') || '',
            href: element.href || ''
        }))
        """
    )
    text = await page.locator("body").inner_text(timeout=20_000)
    places = extract_places_from_links(links, limit=limit)
    if not places:
        places = [
            {"name": name, "profile_url": None}
            for name in extract_place_names(text, limit=limit)
        ]
    return places


async def scrape_google_maps_business_with_page(
    page,
    store: LeadStore,
    place: dict,
    query: str,
    sector: str | None = None,
    zone: str | None = None,
    default_country: str = "CI",
) -> dict:
    name = place["name"]
    maps_url = place.get("profile_url") or build_google_maps_search_url(f"{name} {query}")
    try:
        await page.goto(maps_url, wait_until="domcontentloaded", timeout=60_000)
        await page.wait_for_timeout(5_000)
        links = await page.locator("a").evaluate_all(
            """
            elements => elements.map(element => ({
                text: element.innerText || element.getAttribute('aria-label') || '',
                href: element.href || ''
            }))
            """
        )
        text = await page.locator("body").inner_text(timeout=20_000)
        business = business_from_maps_detail(
            name=name,
            query=query,
            maps_url=maps_url,
            text=text,
            links=links,
            sector=sector,
            zone=zone,
            default_country=default_country,
        )
        saved = store.save_maps_business(business)
        store.log_action("google_maps", "scrape_business", maps_url, "saved" if saved else "updated")
        return {"name": name, "status": "saved" if saved else "updated", "business": business}
    except Exception as exc:
        store.save_error("google_maps_business_failed", str(exc), platform="google_maps", profile_url=maps_url)
        return {"name": name, "status": "error", "error": str(exc)}


async def crawl_google_maps_query_with_page(
    page,
    store: LeadStore,
    query: str,
    limit: int = 20,
    min_rating: float = 4.0,
    min_reviews: int = 20,
    sector: str | None = None,
    zone: str | None = None,
    default_country: str = "CI",
) -> dict:
    url = build_google_maps_search_url(query)
    try:
        store.log_action("google_maps", "crawl_search", url, "started")
        places = await collect_google_maps_places_with_page(page, query, limit)
    except Exception as exc:
        store.save_error("google_maps_search_failed", str(exc), platform="google_maps", profile_url=url)
        store.upsert_maps_search(query, sector, zone, "failed", 0, 0, str(exc))
        return {"query": query, "found": 0, "saved": 0, "saved_businesses": 0, "error": str(exc)}

    saved_candidates = 0
    for place in places:
        if store.save_candidate(
            candidate_from_place(
                place["name"],
                query,
                url,
                profile_url=place.get("profile_url"),
            )
        ):
            saved_candidates += 1

    saved_businesses = 0
    scanned = 0
    for place in places:
        scanned += 1
        result = await scrape_google_maps_business_with_page(
            page=page,
            store=store,
            place=place,
            query=query,
            sector=sector,
            zone=zone,
            default_country=default_country,
        )
        if result.get("status") in {"saved", "updated"}:
            business = result["business"]
            rating = business.get("rating") or 0
            reviews = business.get("review_count") or 0
            if rating >= min_rating and reviews >= min_reviews:
                saved_businesses += 1

    store.upsert_maps_search(query, sector, zone, "done", len(places), saved_businesses)
    return {
        "query": query,
        "found": len(places),
        "saved": saved_candidates,
        "scanned": scanned,
        "saved_businesses": saved_businesses,
    }


async def discover_google_maps_candidates(
    settings: Settings,
    store: LeadStore,
    query: str,
    limit: int = 20,
) -> dict:
    browser = HumanBrowser(settings)
    context = await browser.start()
    try:
        page = await context.new_page()
        return await discover_google_maps_candidates_with_page(page, store, query, limit)
    finally:
        await browser.stop()


async def crawl_google_maps_query(
    settings: Settings,
    store: LeadStore,
    query: str,
    limit: int = 20,
) -> dict:
    meta = google_maps_query_meta(query, settings.config)
    maps_config = settings.config.get("google_maps", {})
    browser = HumanBrowser(settings)
    context = await browser.start()
    try:
        page = await context.new_page()
        return await crawl_google_maps_query_with_page(
            page=page,
            store=store,
            query=query,
            limit=limit,
            min_rating=float(maps_config.get("min_rating", 4.0)),
            min_reviews=int(maps_config.get("min_reviews", 20)),
            sector=meta.get("sector"),
            zone=meta.get("zone"),
            default_country=settings.country,
        )
    finally:
        await browser.stop()


def _looks_like_place_name(line: str) -> bool:
    if len(line) < 3 or len(line) > 90:
        return False

    normalized = _normalize(line)
    if any(marker in normalized for marker in NOISE_MARKERS):
        return False
    if normalized in {"restaurant", "garage", "pharmacie", "magasin", "boutique"}:
        return False

    if normalized.isdigit():
        return False

    if any(char.isdigit() for char in line) and " " not in line:
        return False

    return any(char.isalpha() for char in line)


def _normalize(value: str) -> str:
    return (
        value.casefold()
        .replace("é", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace("à", "a")
        .replace("ç", "c")
    )
