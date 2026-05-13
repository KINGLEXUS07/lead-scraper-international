import asyncio
from pathlib import Path

from src.google_maps import (
    business_from_maps_detail,
    build_google_maps_search_url,
    candidate_from_place,
    extract_business_phone,
    discover_google_maps_candidates_with_page,
    extract_rating,
    extract_review_count,
    extract_place_names,
    extract_places_from_links,
    google_maps_queries_from_config,
    google_maps_query_meta,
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


def test_build_google_maps_search_url():
    assert build_google_maps_search_url("salon coiffure abidjan") == (
        "https://www.google.com/maps/search/salon+coiffure+abidjan"
    )


def test_extract_place_names_filters_maps_noise():
    text = """
Google Maps
Résultats
Salon Awa Cocody
4,5 étoiles
Salon de coiffure
Fermé
Boutique Belle Tresse
Itinéraires
Partager
Salon Awa Cocody
Webpage not available
The webpage could not be loaded because:
"""

    assert extract_place_names(text, limit=10) == ["Salon Awa Cocody", "Boutique Belle Tresse"]


def test_extract_places_from_links_keeps_maps_place_urls():
    links = [
        {"text": "Salomé – Nappy & Happy", "href": "https://www.google.com/maps/place/Salome/data=!4m7"},
        {"text": "Applications Google", "href": "https://www.google.com/intl/fr/about/products"},
        {"text": "Connexion", "href": "https://accounts.google.com/ServiceLogin"},
    ]

    places = extract_places_from_links(links, limit=5)

    assert places == [
        {
            "name": "Salomé – Nappy & Happy",
            "profile_url": "https://www.google.com/maps/place/Salome/data=!4m7",
        }
    ]


def test_candidate_from_place_uses_query_context():
    candidate = candidate_from_place(
        name="Salon Awa Cocody",
        query="salon coiffure abidjan",
        source_url="https://www.google.com/maps/search/salon+coiffure+abidjan",
    )

    assert candidate == {
        "source": "google_maps",
        "candidate_type": "physical_pme",
        "name": "Salon Awa Cocody",
        "activity_domain": "beaute",
        "location": "Cocody",
        "profile_url": None,
        "source_url": "https://www.google.com/maps/search/salon+coiffure+abidjan",
        "priority": 80,
    }


def test_google_maps_queries_from_config_reads_physical_queries():
    config = {
        "discovery": {
            "physical_pme": {
                "queries": ["salon coiffure abidjan", "restaurant cocody"]
            }
        }
    }

    assert google_maps_queries_from_config(config) == [
        "salon coiffure abidjan",
        "restaurant cocody",
    ]


def test_google_maps_queries_from_config_builds_sector_zone_grid():
    config = {
        "google_maps": {
            "zones": ["Cocody", "Marcory"],
            "sectors": ["restaurant", "garage"],
        }
    }

    assert google_maps_queries_from_config(config) == [
        "restaurant Cocody",
        "garage Cocody",
        "restaurant Marcory",
        "garage Marcory",
    ]


def test_google_maps_query_meta_detects_sector_and_zone():
    config = {
        "google_maps": {
            "zones": ["Cocody"],
            "sectors": ["restaurant"],
        }
    }

    assert google_maps_query_meta("restaurant Cocody", config) == {
        "sector": "restaurant",
        "zone": "Cocody",
    }


def test_extract_maps_business_popularity_fields():
    text = """
Restaurant Akwaba
4,5 étoiles
128 avis
Adresse: Rue des Jardins, Cocody, Abidjan
Téléphone: +225 07 08 09 10 11
"""

    assert extract_rating(text) == 4.5
    assert extract_review_count(text) == 128
    assert extract_business_phone(text) == "+2250708091011"


def test_extract_maps_business_phone_uses_default_country():
    text = "Restaurant Lumiere\nTelephone: 01 42 68 53 00\nParis"

    assert extract_business_phone(text, default_country="FR") == "+33142685300"


def test_business_from_maps_detail_extracts_core_fields():
    business = business_from_maps_detail(
        name="Restaurant Akwaba",
        query="restaurant Cocody",
        maps_url="https://www.google.com/maps/place/akwaba",
        text="""
Restaurant Akwaba
4,5 étoiles
128 avis
Rue des Jardins, Cocody, Abidjan
+225 07 08 09 10 11
""",
        links=[
            {"text": "Site Web", "href": "https://akwaba.ci/?utm_source=google"},
            {"text": "Google", "href": "https://www.google.com/maps"},
        ],
        sector="restaurant",
        zone="Cocody",
    )

    assert business["name"] == "Restaurant Akwaba"
    assert business["sector"] == "restaurant"
    assert business["zone"] == "Cocody"
    assert business["phone"] == "+2250708091011"
    assert business["website"] == "https://akwaba.ci/"
    assert business["rating"] == 4.5
    assert business["review_count"] == 128
    assert business["popularity_score"] == 218


def test_discover_google_maps_candidates_with_page_saves_to_store(tmp_path: Path):
    page = FakePage(
        """
Salon Awa Cocody
Salon de coiffure
Boutique Belle Tresse
Itinéraires
""",
        links=[
            {"text": "Salon Awa Cocody", "href": "https://www.google.com/maps/place/Salon+Awa/data=!4m7"},
            {"text": "Boutique Belle Tresse", "href": "https://www.google.com/maps/place/Boutique+Belle+Tresse/data=!4m7"},
        ],
    )
    store = LeadStore(tmp_path / "leads.sqlite")

    result = asyncio.run(
        discover_google_maps_candidates_with_page(
            page=page,
            store=store,
            query="salon coiffure abidjan",
            limit=5,
        )
    )

    assert result == {"query": "salon coiffure abidjan", "found": 2, "saved": 2}
    assert [candidate["name"] for candidate in store.next_candidates(source="google_maps", limit=10)] == [
        "Salon Awa Cocody",
        "Boutique Belle Tresse",
    ]
    assert store.next_candidates(source="google_maps", limit=10)[0]["profile_url"].startswith(
        "https://www.google.com/maps/place/"
    )
    assert page.mouse.wheels == [(0, 1200), (0, 1200)]
    assert store.count_actions_today() == 1
