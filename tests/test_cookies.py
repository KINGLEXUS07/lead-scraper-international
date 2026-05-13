from pathlib import Path

from src.cookies import load_cookie_file, parse_cookie_export


def test_parse_cookie_export_converts_browser_rows_to_playwright_cookies():
    text = """
csrftoken\tfake_csrf\t.instagram.com\t/\t2027-06-10T17:54:15.459Z\t41\t\t✓\t\t\t\tMedium
sessionid\tfake_session\t.instagram.com\t/\tSession\t86\t✓\t✓\tNone\t\t\tMedium
"""

    cookies = parse_cookie_export(text)

    assert cookies == [
        {
            "name": "csrftoken",
            "value": "fake_csrf",
            "domain": ".instagram.com",
            "path": "/",
            "expires": 1812650055,
            "secure": True,
        },
        {
            "name": "sessionid",
            "value": "fake_session",
            "domain": ".instagram.com",
            "path": "/",
            "httpOnly": True,
            "secure": True,
            "sameSite": "None",
        },
    ]


def test_load_cookie_file_returns_empty_list_when_file_is_missing(tmp_path: Path):
    assert load_cookie_file(tmp_path / "missing.tsv") == []


def test_load_cookie_file_reads_tsv_export(tmp_path: Path):
    path = tmp_path / "instagram.tsv"
    path.write_text(
        "ds_user_id\t123\t.instagram.com\t/\t2026-08-04T17:54:15.460Z\t21\t\t✓\tNone\t\t\tMedium",
        encoding="utf-8",
    )

    cookies = load_cookie_file(path)

    assert cookies[0]["name"] == "ds_user_id"
    assert cookies[0]["value"] == "123"
    assert cookies[0]["sameSite"] == "None"


def test_parse_cookie_export_ignores_utf8_bom_on_first_cookie_name():
    text = "\ufeffcsrftoken\tfake\t.instagram.com\t/\tSession\t4\t\t✓\tNone"

    cookies = parse_cookie_export(text)

    assert cookies[0]["name"] == "csrftoken"
