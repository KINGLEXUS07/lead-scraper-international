import asyncio
from pathlib import Path

from src.facebook_search import (
    build_facebook_search_url,
    candidate_from_name,
    discover_facebook_candidates_with_page,
    extract_candidate_names,
    extract_candidate_names_from_links,
    extract_candidate_profiles_from_links,
    facebook_ecommerce_queries_from_config,
)
from src.storage import LeadStore


class FakeLocator:
    def __init__(self, text: str, links: list[dict] | None = None) -> None:
        self.text = text
        self.links = links or []

    async def inner_text(self, timeout: int) -> str:
        return self.text

    async def evaluate_all(self, script: str) -> list[dict]:
        return self.links


class FakeMouse:
    def __init__(self) -> None:
        self.wheels = []

    async def wheel(self, x: int, y: int) -> None:
        self.wheels.append((x, y))


class FakePage:
    def __init__(self, text: str, links: list[dict] | None = None) -> None:
        self.url = "about:blank"
        self.text = text
        self.links = links or []
        self.visited = []
        self.waits = []
        self.mouse = FakeMouse()

    async def goto(self, url: str, wait_until: str, timeout: int) -> None:
        self.url = url
        self.visited.append((url, wait_until, timeout))

    async def wait_for_timeout(self, timeout: int) -> None:
        self.waits.append(timeout)

    def locator(self, selector: str) -> FakeLocator:
        assert selector in ("body", "a")
        return FakeLocator(self.text, self.links)


def test_build_facebook_search_url_targets_pages_search():
    url = build_facebook_search_url("boutique mode abidjan")

    assert url == "https://www.facebook.com/search/pages/?q=boutique+mode+abidjan"


def test_facebook_ecommerce_queries_from_config_reads_ecommerce_queries():
    config = {
        "discovery": {
            "ecommerce": {
                "queries": ["boutique mode abidjan", "cosmetique abidjan"]
            }
        }
    }

    assert facebook_ecommerce_queries_from_config(config) == [
        "boutique mode abidjan",
        "cosmetique abidjan",
    ]


def test_extract_candidate_names_filters_facebook_noise():
    text = """
Résultats de recherche
Pages
Boutique Merveille Abidjan
Page · Shopping et vente au détail
12 K followers
Mode Chic 225
Groupe privé
Voir plus
Boutique Merveille Abidjan
Trouver vos ami(e)s
Résultats de la recherche
"""

    names = extract_candidate_names(text, limit=10)

    assert names == ["Boutique Merveille Abidjan", "Mode Chic 225"]


def test_extract_candidate_names_from_links_prefers_profile_links():
    links = [
        {"text": "Facebook", "href": "https://www.facebook.com/"},
        {"text": "Accueil", "href": "https://www.facebook.com/"},
        {"text": "Pages", "href": "https://www.facebook.com/search/pages/?q=x"},
        {"text": "Trouver vos ami(e)s", "href": "https://www.facebook.com/friends/"},
        {"text": "Résultats de la recherche", "href": "https://www.facebook.com/search/pages/?q=x"},
        {"text": "Boutique Merveille Abidjan", "href": "https://www.facebook.com/boutiquemerveille"},
        {"text": "Photo de profil de Mode Chic 225, voir la story", "href": "https://www.facebook.com/profile.php?id=123"},
        {"text": "Tim & Pharell", "href": "https://www.facebook.com/stories/123/456/"},
        {"text": "Acheter", "href": "https://l.facebook.com/l.php?u=https%3A%2F%2Fshop.example"},
        {"text": "2 discussions non lues", "href": "https://www.facebook.com/messages/"},
        {"text": "Nombre de notifications non lues", "href": "https://www.facebook.com/notifications/"},
        {"text": "Sponsorisé", "href": "https://www.facebook.com/ads/about/"},
        {"text": "Voir plus", "href": "https://www.facebook.com/search/pages/?q=x"},
    ]

    names = extract_candidate_names_from_links(links, limit=10)

    assert names == ["Boutique Merveille Abidjan", "Mode Chic 225"]


def test_extract_candidate_profiles_from_links_keeps_profile_url():
    links = [
        {"text": "Photo de profil de Mode Chic 225, voir la story", "href": "https://www.facebook.com/profile.php?id=123"},
    ]

    profiles = extract_candidate_profiles_from_links(links, limit=10)

    assert profiles == [
        {"name": "Mode Chic 225", "profile_url": "https://www.facebook.com/profile.php?id=123"}
    ]


def test_candidate_from_name_uses_query_context():
    candidate = candidate_from_name(
        name="Boutique Merveille Abidjan",
        query="boutique mode abidjan",
        source_url="https://www.facebook.com/search/pages/?q=boutique+mode+abidjan",
        profile_url="https://www.facebook.com/boutiquemerveille",
        candidate_type="ecommerce",
    )

    assert candidate == {
        "source": "facebook_search",
        "candidate_type": "ecommerce",
        "name": "Boutique Merveille Abidjan",
        "activity_domain": "mode",
        "location": "Abidjan",
        "profile_url": "https://www.facebook.com/boutiquemerveille",
        "source_url": "https://www.facebook.com/search/pages/?q=boutique+mode+abidjan",
        "priority": 65,
    }


def test_candidate_from_name_supports_physical_pme():
    candidate = candidate_from_name(
        name="Salon Awa Cocody",
        query="salon coiffure abidjan",
        source_url="https://www.facebook.com/search/pages/?q=salon+coiffure+abidjan",
        profile_url="https://www.facebook.com/salonawa",
        candidate_type="physical_pme",
    )

    assert candidate["candidate_type"] == "physical_pme"
    assert candidate["activity_domain"] == "beaute"
    assert candidate["location"] == "Cocody"
    assert candidate["priority"] == 75


def test_discover_facebook_candidates_with_page_saves_to_store(tmp_path: Path):
    page = FakePage(
        "fallback text should not be needed",
        links=[
            {"text": "Boutique Merveille Abidjan", "href": "https://www.facebook.com/boutiquemerveille"},
            {"text": "Mode Chic 225", "href": "https://www.facebook.com/profile.php?id=123"},
        ],
    )
    store = LeadStore(tmp_path / "leads.sqlite")

    result = asyncio.run(
        discover_facebook_candidates_with_page(
            page=page,
            store=store,
            query="boutique mode abidjan",
            limit=5,
        )
    )

    assert result == {"query": "boutique mode abidjan", "found": 2, "saved": 2}
    assert [candidate["name"] for candidate in store.next_candidates(limit=10)] == [
        "Boutique Merveille Abidjan",
        "Mode Chic 225",
    ]
    assert store.next_candidates(limit=10)[0]["profile_url"] == "https://www.facebook.com/boutiquemerveille"
    assert page.mouse.wheels == [(0, 1200), (0, 1200)]
    assert store.count_actions_today() == 1


def test_discover_facebook_candidates_with_page_returns_error_on_timeout(tmp_path: Path):
    class BrokenPage(FakePage):
        async def goto(self, url: str, wait_until: str, timeout: int) -> None:
            raise TimeoutError("navigation timeout")

    store = LeadStore(tmp_path / "leads.sqlite")

    result = asyncio.run(
        discover_facebook_candidates_with_page(
            page=BrokenPage("", []),
            store=store,
            query="boutique mode abidjan",
            limit=5,
        )
    )

    assert result == {
        "query": "boutique mode abidjan",
        "found": 0,
        "saved": 0,
        "error": "navigation timeout",
    }
