from src.cli import format_session_results
from src.cli import format_discovery_result
from src.cli import format_discovery_results
from src.cli import format_enrichment_results


def test_format_session_results_outputs_one_line_per_platform():
    results = [
        {"platform": "instagram", "state": "logged_in", "url": "https://www.instagram.com/"},
        {"platform": "facebook", "state": "login_required", "url": "https://www.facebook.com/"},
    ]

    assert format_session_results(results) == (
        "instagram: logged_in https://www.instagram.com/\n"
        "facebook: login_required https://www.facebook.com/"
    )


def test_format_session_results_includes_error_when_present():
    results = [
        {
            "platform": "facebook",
            "state": "error",
            "url": "https://www.facebook.com/",
            "error": "network failed",
        }
    ]

    assert format_session_results(results) == (
        "facebook: error https://www.facebook.com/ | network failed"
    )


def test_format_discovery_result():
    result = {"query": "boutique mode abidjan", "found": 8, "saved": 5}

    assert format_discovery_result(result) == "facebook_search: found=8 saved=5 query=boutique mode abidjan"


def test_format_discovery_result_accepts_label():
    result = {"query": "salon coiffure abidjan", "found": 2, "saved": 2}

    assert format_discovery_result(result, label="google_maps") == (
        "google_maps: found=2 saved=2 query=salon coiffure abidjan"
    )


def test_format_discovery_result_includes_error():
    result = {
        "query": "boutique mode abidjan",
        "found": 0,
        "saved": 0,
        "error": "navigation timeout",
    }

    assert format_discovery_result(result) == (
        "facebook_search: found=0 saved=0 query=boutique mode abidjan | navigation timeout"
    )


def test_format_discovery_results_summarizes_batch():
    results = [
        {"query": "a", "found": 2, "saved": 1},
        {"query": "b", "found": 3, "saved": 2},
    ]

    assert format_discovery_results(results) == "facebook_search_batch: queries=2 found=5 saved=3"


def test_format_discovery_results_accepts_label():
    results = [{"query": "a", "found": 2, "saved": 1}]

    assert format_discovery_results(results, label="google_maps_batch") == (
        "google_maps_batch: queries=1 found=2 saved=1"
    )


def test_format_enrichment_results_outputs_summary():
    results = [
        {"candidate_id": 1, "status": "enriched", "saved": True},
        {"candidate_id": 2, "status": "no_whatsapp", "saved": False},
    ]

    assert format_enrichment_results(results) == "facebook_enrich: total=2 enriched=1 saved=1"


def test_format_fast_enrichment_results_outputs_label():
    results = [{"candidate_id": 1, "status": "enriched", "saved": True}]

    assert format_enrichment_results(results, label="facebook_fast_enrich") == (
        "facebook_fast_enrich: total=1 enriched=1 saved=1"
    )


def test_format_export_result():
    from src.cli import format_export_result

    assert format_export_result(12, "data/leads.csv") == "export_csv: rows=12 path=data/leads.csv"


def test_run_no_proxy_status_disables_brightdata(monkeypatch, capsys):
    monkeypatch.setenv("BRD_HOST", "brd.superproxy.io")
    monkeypatch.setenv("BRD_PORT", "33335")
    monkeypatch.setenv("BRD_USER", "user")
    monkeypatch.setenv("BRD_PASS", "pass")

    from src.cli import run

    assert run(["status", "--no-proxy"]) == 0

    output = capsys.readouterr().out
    assert "Bright Data proxy configured: False" in output


def test_should_stop_for_action_limit():
    from src.cli import should_stop_for_action_limit
    from src.human_behavior import HumanBehaviorPolicy

    assert should_stop_for_action_limit(actions_today=120, policy=HumanBehaviorPolicy(daily_action_limit=120))
    assert not should_stop_for_action_limit(actions_today=119, policy=HumanBehaviorPolicy(daily_action_limit=120))
