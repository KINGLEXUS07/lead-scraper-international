from datetime import datetime, timezone
from pathlib import Path


SAMESITE_VALUES = {"lax": "Lax", "strict": "Strict", "none": "None"}


def load_cookie_file(path: str | Path) -> list[dict]:
    cookie_path = Path(path)
    if not cookie_path.exists():
        return []
    return parse_cookie_export(cookie_path.read_text(encoding="utf-8"))


def parse_cookie_export(text: str) -> list[dict]:
    cookies = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        parts = line.split("\t")
        if len(parts) < 5:
            continue

        cookie = {
            "name": parts[0].lstrip("\ufeff"),
            "value": parts[1],
            "domain": parts[2],
            "path": parts[3],
        }

        expires = _parse_expires(parts[4])
        if expires is not None:
            cookie["expires"] = expires

        if len(parts) > 6 and parts[6] == "✓":
            cookie["httpOnly"] = True

        if len(parts) > 7 and parts[7] == "✓":
            cookie["secure"] = True

        if len(parts) > 8:
            same_site = SAMESITE_VALUES.get(parts[8].strip().lower())
            if same_site:
                cookie["sameSite"] = same_site

        cookies.append(cookie)

    return cookies


def _parse_expires(value: str) -> int | None:
    if not value or value.lower() == "session":
        return None

    normalized = value.replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(normalized).timestamp())
    except ValueError:
        return None
