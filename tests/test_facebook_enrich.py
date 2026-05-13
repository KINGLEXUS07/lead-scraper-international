import asyncio
from pathlib import Path

from src.facebook_enrich import (
    build_facebook_lead,
    enrich_facebook_candidate_with_page,
    enrich_facebook_candidates,
    extract_facebook_contact_text,
    select_enrichable_facebook_candidates,
)
from src.settings import Settings
from src.storage import LeadStore


class FakeLocator:
    def __init__(self, text: str) -> None:
        self.text = text

    async def inner_text(self, timeout: int) -> str:
        return self.text


class FakePage:
    def __init__(self, text: str) -> None:
        self.url = "about:blank"
        self.text = text
        self.visited = []
        self.waits = []

    async def goto(self, url: str, wait_until: str, timeout: int) -> None:
        self.url = url
        self.visited.append((url, wait_until, timeout))

    async def wait_for_timeout(self, timeout: int) -> None:
        self.waits.append(timeout)

    def locator(self, selector: str) -> FakeLocator:
        assert selector == "body"
        return FakeLocator(self.text)


def test_build_facebook_lead_extracts_contact_fields():
    candidate = {
        "name": "Malala boutique",
        "profile_url": "https://www.facebook.com/malalaboutique",
    }
    text = "Malala boutique\nBoutique mode Abidjan\nWhatsApp +225 07 08 09 10 11\n1.2K followers"

    lead = build_facebook_lead(candidate, text)

    assert lead == {
        "platform": "facebook",
        "profile_url": "https://www.facebook.com/malalaboutique",
        "pme_name": "Malala boutique",
        "whatsapp": "+2250708091011",
        "activity_domain": "mode",
        "location": "Abidjan",
        "followers": 1200,
        "bio": text,
        "scrape_status": "ok",
    }


def test_extract_facebook_contact_text_keeps_header_and_contact_lines():
    text = "\n".join(
        [
            "Malala boutique",
            "Boutique mode Abidjan",
            "1.2K followers",
            "Accueil",
            "Publications",
            "22 min · Nouvelle collection disponible",
            "WhatsApp +225 07 08 09 10 11",
            "Commentaires",
        ]
    )

    contact_text = extract_facebook_contact_text(text)

    assert "Malala boutique" in contact_text
    assert "Boutique mode Abidjan" in contact_text
    assert "1.2K followers" in contact_text
    assert "WhatsApp +225 07 08 09 10 11" in contact_text
    assert "22 min" not in contact_text
    assert "Commentaires" not in contact_text


def test_build_facebook_lead_prefers_header_bio_over_full_feed():
    candidate = {
        "name": "Malala boutique",
        "profile_url": "https://www.facebook.com/malalaboutique",
    }
    text = "\n".join(
        [
            "Malala boutique",
            "Boutique mode Abidjan",
            "1.2K followers",
            "Publications",
            "22 min · post récent sans contact",
            "WhatsApp +225 07 08 09 10 11",
        ]
    )

    lead = build_facebook_lead(candidate, text)

    assert lead["whatsapp"] == "+2250708091011"
    assert lead["followers"] == 1200
    assert "22 min" not in lead["bio"]


def test_enrich_facebook_candidate_with_page_saves_lead(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    store.save_candidate(
        {
            "source": "facebook_search",
            "candidate_type": "ecommerce",
            "name": "Malala boutique",
            "location": "Abidjan",
            "profile_url": "https://www.facebook.com/malalaboutique",
            "priority": 65,
        }
    )
    candidate = store.next_candidates(source="facebook_search", limit=1)[0]
    page = FakePage("Malala boutique\nMode Abidjan\nWhatsApp +225 07 08 09 10 11")

    result = asyncio.run(enrich_facebook_candidate_with_page(page, store, candidate))

    assert result == {"candidate_id": candidate["id"], "status": "enriched", "saved": True}
    assert store.count_leads() == {"facebook": 1}
    assert store.next_candidates(source="facebook_search", limit=1) == []
    assert store.count_actions_today() == 1


def test_fast_enrich_uses_short_wait_and_text_timeout(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    candidate = {
        "id": 1,
        "name": "Fast Boutique",
        "profile_url": "https://www.facebook.com/fastboutique",
    }
    page = FakePage("Fast Boutique\nWhatsApp +225 07 08 09 10 11")

    result = asyncio.run(enrich_facebook_candidate_with_page(page, store, candidate, fast=True))

    assert result == {"candidate_id": 1, "status": "enriched", "saved": True}
    assert page.waits == [2500]


def test_enrich_facebook_candidates_accepts_fast_mode(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    settings = Settings(country="CI", config={}, brightdata=None)

    assert asyncio.run(enrich_facebook_candidates(settings, store, limit=0, fast=True)) == []


def test_enrich_facebook_candidate_without_profile_url_is_skipped(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    candidate = {"id": 123, "name": "No URL", "profile_url": None}

    result = asyncio.run(enrich_facebook_candidate_with_page(FakePage(""), store, candidate))

    assert result == {"candidate_id": 123, "status": "missing_profile_url", "saved": False}


def test_select_enrichable_facebook_candidates_skips_missing_profile_url(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    store.save_candidate(
        {
            "source": "facebook_search",
            "candidate_type": "ecommerce",
            "name": "No URL",
            "location": "Abidjan",
        }
    )
    store.save_candidate(
        {
            "source": "facebook_search",
            "candidate_type": "ecommerce",
            "name": "With URL",
            "location": "Abidjan",
            "profile_url": "https://www.facebook.com/withurl",
        }
    )

    candidates = select_enrichable_facebook_candidates(store, limit=1)

    assert len(candidates) == 1
    assert candidates[0]["name"] == "With URL"
