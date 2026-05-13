from pathlib import Path

from src.settings import load_settings


def test_load_settings_can_disable_brightdata_proxy(tmp_path: Path, monkeypatch):
    config = tmp_path / "config.yaml"
    config.write_text('country: "CI"\n', encoding="utf-8")
    monkeypatch.setenv("BRD_HOST", "brd.superproxy.io")
    monkeypatch.setenv("BRD_PORT", "33335")
    monkeypatch.setenv("BRD_USER", "user")
    monkeypatch.setenv("BRD_PASS", "pass")
    monkeypatch.setenv("DISABLE_BRIGHTDATA_PROXY", "1")

    settings = load_settings(config)

    assert settings.brightdata is None
