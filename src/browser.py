import random
import uuid
from pathlib import Path

from playwright.async_api import BrowserContext, Page, async_playwright

from src.cookies import load_cookie_file
from src.human_behavior import (
    HumanBehaviorPolicy,
    action_delay_ms,
    detect_risk_state,
    scroll_plan,
)
from src.settings import Settings


BLOCKED_RESOURCE_TYPES = {"image", "media", "font"}
BLOCKED_STATUS_MARKERS = (
    "captcha",
    "verify you are human",
    "confirm you're not a robot",
    "login required",
    "connectez-vous",
)


def is_profile_lock_error(error: str) -> bool:
    return "Opening in existing browser session" in error


class HumanBrowser:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._playwright = None
        self.context: BrowserContext | None = None
        self.policy = self._load_policy()

    async def start(self) -> BrowserContext:
        browser_config = self.settings.config.get("browser", {})
        user_data_dir = Path(browser_config.get("user_data_dir", "data/chrome-profile"))
        user_data_dir.mkdir(parents=True, exist_ok=True)

        self._playwright = await async_playwright().start()
        proxy = self._proxy_config()

        try:
            self.context = await self._launch_context(user_data_dir, browser_config, proxy)
        except Exception as exc:
            if not is_profile_lock_error(str(exc)):
                raise
            fallback_dir = Path("data/chrome-runtime") / uuid.uuid4().hex
            fallback_dir.mkdir(parents=True, exist_ok=True)
            self.context = await self._launch_context(fallback_dir, browser_config, proxy)

        await self.context.route("**/*", self._route_text_first)
        await self._load_session_cookies()
        return self.context

    async def stop(self) -> None:
        if self.context:
            await self.context.close()
        if self._playwright:
            await self._playwright.stop()

    async def open_search_then_click(self, search_url: str, link_text: str) -> Page:
        page = await self._page()
        await page.goto(search_url, wait_until="domcontentloaded", timeout=60_000)
        await self.human_pause()
        await self.human_scroll(page)
        await page.get_by_text(link_text, exact=False).first.click(timeout=15_000)
        await self.human_pause()
        return page

    async def get_text(self, page: Page) -> str:
        text = await page.locator("body").inner_text(timeout=20_000)
        risk_state = detect_risk_state(text)
        if risk_state != "ok":
            raise RuntimeError(risk_state)
        return text

    async def human_pause(self) -> None:
        page = await self._page()
        await page.wait_for_timeout(action_delay_ms(self.policy, self._random()))

    async def human_scroll(self, page: Page) -> None:
        steps = self.policy.scroll_steps[1]
        plan = scroll_plan(self.policy, [self._random() for _ in range(steps)])
        for step in plan:
            await page.mouse.wheel(0, step["delta_y"])
            await page.wait_for_timeout(step["pause_ms"])

    async def _page(self) -> Page:
        if not self.context:
            raise RuntimeError("browser_not_started")
        if self.context.pages:
            return self.context.pages[0]
        return await self.context.new_page()

    async def _route_text_first(self, route) -> None:
        if route.request.resource_type in BLOCKED_RESOURCE_TYPES:
            await route.abort()
            return
        await route.continue_()

    async def _launch_context(
        self,
        user_data_dir: Path,
        browser_config: dict,
        proxy: dict | None,
    ) -> BrowserContext:
        return await self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=bool(browser_config.get("headless", False)),
            proxy=proxy,
            ignore_https_errors=True,
            viewport={"width": 1366, "height": 768},
            locale="fr-FR",
            timezone_id="Africa/Abidjan",
        )

    def _proxy_config(self) -> dict | None:
        if not self.settings.brightdata:
            return None
        return {
            "server": self.settings.brightdata.server,
            "username": self.settings.brightdata.username,
            "password": self.settings.brightdata.password,
        }

    async def _load_session_cookies(self) -> None:
        if not self.context:
            raise RuntimeError("browser_not_started")

        cookie_files = self.settings.config.get("browser", {}).get("cookie_files", {})
        cookies = []
        for path in cookie_files.values():
            cookies.extend(load_cookie_file(path))

        if cookies:
            await self.context.add_cookies(cookies)

    def _load_policy(self) -> HumanBehaviorPolicy:
        config = self.settings.config.get("human_behavior", {})
        return HumanBehaviorPolicy(
            action_delay_sec=tuple(config.get("action_delay_sec", (2, 6))),
            profile_delay_sec=tuple(config.get("profile_delay_sec", (15, 35))),
            scroll_steps=tuple(config.get("scroll_steps", (2, 5))),
            scroll_px=tuple(config.get("scroll_px", (250, 900))),
            daily_action_limit=int(config.get("daily_action_limit", 120)),
            work_start_hour=int(config.get("work_start_hour", 8)),
            work_end_hour=int(config.get("work_end_hour", 21)),
        )

    def _random(self) -> float:
        return random.random()
