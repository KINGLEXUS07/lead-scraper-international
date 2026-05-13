from src.storage import LeadStore


def seed_candidate(store: LeadStore, candidate: dict) -> bool:
    return store.save_candidate(candidate)


def seed_demo_candidates(store: LeadStore) -> int:
    candidates = [
        {
            "source": "google_maps",
            "candidate_type": "physical_pme",
            "name": "Salon Awa Cocody",
            "activity_domain": "beaute",
            "location": "Cocody",
            "source_url": "https://maps.google.com/",
            "priority": 80,
        },
        {
            "source": "tiktok_search",
            "candidate_type": "ecommerce",
            "name": "Mode Chic Abidjan",
            "activity_domain": "mode",
            "location": "Abidjan",
            "source_url": "https://www.tiktok.com/search?q=mode%20abidjan",
            "priority": 60,
        },
    ]
    return sum(1 for candidate in candidates if seed_candidate(store, candidate))
