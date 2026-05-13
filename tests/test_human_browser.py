import asyncio

from src.browser import HumanBrowser
from src.settings import Settings


class FakePage:
    def __init__(self) -> None:
        self.waits = []
        self.wheels = []
        self.mouse = self

    async def wait_for_timeout(self, timeout: int) -> None:
        self.waits.append(timeout)

    async def wheel(self, x: int, y: int) -> None:
        self.wheels.append((x, y))


def test_human_browser_uses_policy_for_pause():
    settings = Settings(
        country="CI",
        config={"human_behavior": {"action_delay_sec": [2, 5]}},
        brightdata=None,
    )
    browser = HumanBrowser(settings)
    page = FakePage()

    async def fake_page():
        return page

    browser._page = fake_page
    browser._random = lambda: 0.5

    asyncio.run(browser.human_pause())

    assert page.waits == [3500]


def test_human_browser_uses_policy_for_scroll():
    settings = Settings(
        country="CI",
        config={"human_behavior": {"scroll_steps": [2, 2], "scroll_px": [300, 900]}},
        brightdata=None,
    )
    browser = HumanBrowser(settings)
    browser._random = lambda: 0.5
    page = FakePage()

    asyncio.run(browser.human_scroll(page))

    assert page.wheels == [(0, 600), (0, 600)]
    assert page.waits == [1500, 1500]
