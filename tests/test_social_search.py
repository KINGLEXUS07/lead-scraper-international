import asyncio
from pathlib import Path

from src.social_search import (
    build_google_social_search_url,
    discover_social_candidates_with_page,
    extract_facebook_profiles_from_google_links,
)
from src.storage import LeadStore


class FakeLocator:
    def __init__(self, links: list[dict]) -> None:
        self.links = links

    async def evaluate_all(self, script: str) -> list[dict]:
        return self.links


class FakePage:
    def __init__(self, links: list[dict]) -> None:
        self.url = "about:blank"
        self.links = links
        self.visited = []
        self.waits = []

    async def goto(self, url: str, wait_until: str, timeout: int) -> None:
        self.url = url
        self.visited.append((url, wait_until, timeout))

    async def wait_for_timeout(self, timeout: int) -> None:
        self.waits.append(timeout)

    def locator(self, selector: str) -> FakeLocator:
        assert selector == "a"
        return FakeLocator(self.links)


def test_build_google_social_search_url_targets_facebook_profiles():
    assert build_google_social_search_url("salon coiffure abidjan", "facebook") == (
        "https://www.google.com/search?q=site%3Afacebook.com+salon+coiffure+abidjan"
    )


def test_extract_facebook_profiles_from_google_links():
    links = [
        {"text": "Salon Awa Cocody | Facebook", "href": "https://www.google.com/url?q=https://www.facebook.com/salonawa&sa=U"},
        {"text": "Facebook login", "href": "https://www.facebook.com/login/"},
        {"text": "Boutique Belle Tresse", "href": "https://www.facebook.com/belletresse?ref=br_rs"},
    ]

    profiles = extract_facebook_profiles_from_google_links(links, limit=10)

    assert profiles == [
        {"name": "Salon Awa Cocody", "profile_url": "https://www.facebook.com/salonawa"},
        {"name": "Boutique Belle Tresse", "profile_url": "https://www.facebook.com/belletresse"},
    ]


def test_discover_social_candidates_with_page_saves_physical_candidates(tmp_path: Path):
    page = FakePage(
        [
            {"text": "Salon Awa Cocody | Facebook", "href": "https://www.google.com/url?q=https://www.facebook.com/salonawa&sa=U"},
        ]
    )
    store = LeadStore(tmp_path / "leads.sqlite")

    result = asyncio.run(
        discover_social_candidates_with_page(
            page=page,
            store=store,
            query="salon coiffure abidjan",
            platform="facebook",
            candidate_type="physical_pme",
            limit=5,
        )
    )

    assert result == {"query": "salon coiffure abidjan", "found": 1, "saved": 1}
    candidate = store.next_candidates(source="google_social_search", limit=1)[0]
    assert candidate["name"] == "Salon Awa Cocody"
    assert candidate["profile_url"] == "https://www.facebook.com/salonawa"
    assert store.count_actions_today() == 1
