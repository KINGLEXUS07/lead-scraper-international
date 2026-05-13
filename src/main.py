from src.cli import run
from src.parser import classify_domain, extract_location, extract_whatsapp, parse_followers


def build_lead(platform: str, profile_url: str, raw_text: str) -> dict:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    pme_name = lines[0] if lines else None

    return {
        "platform": platform,
        "profile_url": profile_url,
        "pme_name": pme_name,
        "whatsapp": extract_whatsapp(raw_text),
        "activity_domain": classify_domain(raw_text),
        "location": extract_location(raw_text),
        "followers": parse_followers(raw_text),
        "bio": raw_text,
        "scrape_status": "ok",
    }


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
