from src.browser import HumanBrowser
from src.session_check import detect_session_state
from src.settings import Settings


SESSION_URLS = {
    "instagram": "https://www.instagram.com/",
    "facebook": "https://www.facebook.com/",
}


async def check_session_with_page(platform: str, page) -> dict:
    url = SESSION_URLS[platform]
    last_error = None
    for attempt in range(2):
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            await page.wait_for_timeout(18_000)
            text = await page.locator("body").inner_text(timeout=20_000)
            state = detect_session_state(platform, page.url, text)
            return {"platform": platform, "state": state, "url": page.url}
        except Exception as exc:
            last_error = exc
            if attempt == 0:
                await page.wait_for_timeout(2_000)

    error = str(last_error) if last_error else "unknown_error"
    return {
        "platform": platform,
        "state": "error",
        "url": url,
        "error": error,
    }


async def check_sessions(settings: Settings, platforms: list[str] | None = None) -> list[dict]:
    selected_platforms = platforms or list(SESSION_URLS)
    browser = HumanBrowser(settings)
    context = await browser.start()
    try:
        return await check_sessions_with_context(context, selected_platforms)
    finally:
        await browser.stop()


async def check_sessions_with_context(context, platforms: list[str]) -> list[dict]:
    results = []
    for platform in platforms:
        if platform not in SESSION_URLS:
            results.append(
                {
                    "platform": platform,
                    "state": "unsupported",
                    "url": "",
                    "error": "unsupported_platform",
                }
            )
            continue
        page = await context.new_page()
        results.append(await check_session_with_page(platform, page))
    return results
