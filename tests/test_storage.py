from pathlib import Path

from src.storage import LeadStore


def test_save_lead_deduplicates_by_platform_and_profile_url(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    lead = {
        "platform": "instagram",
        "profile_url": "https://instagram.com/example",
        "pme_name": "Example PME",
        "whatsapp": "+2250708091011",
        "activity_domain": "beaute",
        "location": "Cocody",
        "followers": 1200,
        "bio": "Salon coiffure Cocody +225 07 08 09 10 11",
    }

    assert store.save_lead(lead) is True
    assert store.save_lead(lead) is False
    assert store.count_leads() == {"instagram": 1}


def test_visited_profiles_are_tracked(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")

    assert store.is_visited("facebook", "https://facebook.com/page") is False

    store.mark_visited("facebook", "https://facebook.com/page")

    assert store.is_visited("facebook", "https://facebook.com/page") is True


def test_save_candidate_deduplicates_by_source_and_name(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    candidate = {
        "source": "google_maps",
        "candidate_type": "physical_pme",
        "name": "Salon Awa Cocody",
        "activity_domain": "beaute",
        "location": "Cocody",
        "profile_url": "https://www.facebook.com/salonawa",
        "source_url": "https://maps.google.com/?cid=123",
        "priority": 80,
    }

    assert store.save_candidate(candidate) is True
    assert store.save_candidate(candidate) is False

    pending = store.next_candidates(limit=5)
    assert len(pending) == 1
    assert pending[0]["name"] == "Salon Awa Cocody"
    assert pending[0]["candidate_type"] == "physical_pme"
    assert pending[0]["profile_url"] == "https://www.facebook.com/salonawa"


def test_candidate_status_can_be_updated(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    store.save_candidate(
        {
            "source": "tiktok_search",
            "candidate_type": "ecommerce",
            "name": "Mode Chic Abidjan",
            "activity_domain": "mode",
            "location": "Abidjan",
            "source_url": "https://www.tiktok.com/search?q=mode%20abidjan",
            "priority": 60,
        }
    )

    candidate = store.next_candidates(limit=1)[0]
    store.mark_candidate_status(candidate["id"], "enriched")

    assert store.next_candidates(limit=1) == []


def test_save_candidate_updates_profile_url_on_duplicate(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    base = {
        "source": "facebook_search",
        "candidate_type": "ecommerce",
        "name": "AbidjanBoutique",
        "activity_domain": "mode",
        "location": "Abidjan",
        "source_url": "https://www.facebook.com/search/pages/?q=x",
        "priority": 65,
    }

    assert store.save_candidate(base) is True
    assert store.save_candidate({**base, "profile_url": "https://www.facebook.com/Abidjanboutique"}) is False

    assert store.next_candidates(limit=1)[0]["profile_url"] == "https://www.facebook.com/Abidjanboutique"


def test_next_candidates_can_filter_by_source(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    store.save_candidate(
        {
            "source": "facebook_search",
            "candidate_type": "ecommerce",
            "name": "AbidjanBoutique",
            "location": "Abidjan",
            "priority": 65,
        }
    )
    store.save_candidate(
        {
            "source": "google_maps",
            "candidate_type": "physical_pme",
            "name": "Salon Awa",
            "location": "Cocody",
            "priority": 80,
        }
    )

    assert [row["name"] for row in store.next_candidates(source="facebook_search", limit=10)] == [
        "AbidjanBoutique"
    ]


def test_log_action_and_count_today(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")

    store.log_action("facebook", "search", "https://www.facebook.com/search/pages/?q=x", "ok")
    store.log_action("facebook", "scroll", "https://www.facebook.com/search/pages/?q=x", "ok")

    assert store.count_actions_today() == 2


def test_save_maps_business_and_export(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")
    business = {
        "name": "Restaurant Akwaba",
        "sector": "restaurant",
        "zone": "Cocody",
        "category": "restaurant",
        "address": "Rue des Jardins, Cocody, Abidjan",
        "phone": "+2250708091011",
        "website": "https://akwaba.ci/",
        "rating": 4.5,
        "review_count": 128,
        "maps_url": "https://www.google.com/maps/place/akwaba",
        "search_query": "restaurant Cocody",
        "popularity_score": 218,
        "raw_text": "Restaurant Akwaba",
    }

    assert store.save_maps_business(business) is True
    assert store.save_maps_business({**business, "review_count": 140, "popularity_score": 230}) is False

    assert store.count_maps_businesses() == {"total": 1, "with_phone": 1, "popular": 1}
    assert store.export_maps_businesses_csv(tmp_path / "maps.csv") == 1


def test_maps_search_progress_upserts(tmp_path: Path):
    store = LeadStore(tmp_path / "leads.sqlite")

    store.upsert_maps_search("restaurant Cocody", "restaurant", "Cocody", "running")
    store.upsert_maps_search("restaurant Cocody", "restaurant", "Cocody", "done", 10, 4)

    with store.connect() as conn:
        row = conn.execute(
            "SELECT query, status, found_count, saved_count FROM maps_search_progress"
        ).fetchone()

    assert dict(row) == {
        "query": "restaurant Cocody",
        "status": "done",
        "found_count": 10,
        "saved_count": 4,
    }
