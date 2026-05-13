import asyncio

from src.session_runner import SESSION_URLS, check_session_with_page
from src.session_runner import check_sessions_with_context


class FakeLocator:
    def __init__(self, text: str) -> None:
        self.text = text

    async def inner_text(self, timeout: int) -> str:
        return self.text


class FakePage:
    def __init__(self, url: str, text: str) -> None:
        self.url = url
        self.text = text
        self.visited = []
        self.waits = []

    async def goto(self, url: str, wait_until: str, timeout: int) -> None:
        self.visited.append((url, wait_until, timeout))
        self.url = url

    async def wait_for_timeout(self, timeout: int) -> None:
        self.waits.append(timeout)

    def locator(self, selector: str) -> FakeLocator:
        assert selector == "body"
        return FakeLocator(self.text)


def test_check_session_with_page_visits_platform_home_and_detects_state():
    page = FakePage(
        url="about:blank",
        text="Accueil Rechercher Explorer Reels Messages Notifications Profil",
    )

    result = asyncio.run(check_session_with_page("instagram", page))

    assert result == {"platform": "instagram", "state": "logged_in", "url": SESSION_URLS["instagram"]}
    assert page.visited == [(SESSION_URLS["instagram"], "domcontentloaded", 60000)]
    assert page.waits == [18000]


def test_check_session_with_page_returns_error_state_on_navigation_failure():
    class BrokenPage(FakePage):
        async def goto(self, url: str, wait_until: str, timeout: int) -> None:
            raise RuntimeError("network failed")

    result = asyncio.run(check_session_with_page("facebook", BrokenPage("about:blank", "")))

    assert result == {
        "platform": "facebook",
        "state": "error",
        "url": SESSION_URLS["facebook"],
        "error": "network failed",
    }


def test_check_session_with_page_retries_transient_navigation_failure():
    class FlakyPage(FakePage):
        async def goto(self, url: str, wait_until: str, timeout: int) -> None:
            self.visited.append((url, wait_until, timeout))
            if len(self.visited) == 1:
                raise RuntimeError("temporary tunnel failed")
            self.url = url

    page = FlakyPage(
        url="about:blank",
        text="Accueil Rechercher Explorer Reels Messages Notifications Profil",
    )

    result = asyncio.run(check_session_with_page("instagram", page))

    assert result["state"] == "logged_in"
    assert len(page.visited) == 2


class FakeContext:
    def __init__(self) -> None:
        self.created = 0

    async def new_page(self) -> FakePage:
        self.created += 1
        return FakePage(
            url="about:blank",
            text="Accueil Amis Marketplace Groupes Menu Notifications",
        )


def test_check_sessions_with_context_uses_one_fresh_page_per_platform():
    context = FakeContext()

    results = asyncio.run(check_sessions_with_context(context, ["facebook", "facebook"]))

    assert context.created == 2
    assert [result["state"] for result in results] == ["logged_in", "logged_in"]
