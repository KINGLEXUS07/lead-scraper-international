from src.browser import is_profile_lock_error


def test_is_profile_lock_error_detects_existing_browser_session():
    error = "Browser logs:\n[pid=123][out] Opening in existing browser session."

    assert is_profile_lock_error(error) is True


def test_is_profile_lock_error_ignores_unrelated_errors():
    assert is_profile_lock_error("net::ERR_CONNECTION_TIMED_OUT") is False
