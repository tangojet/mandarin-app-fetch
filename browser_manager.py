"""Playwright singleton browser lifecycle management."""

from __future__ import annotations

import logging
from typing import Dict, Optional

from playwright.async_api import Browser, BrowserContext, async_playwright

import cookie_manager

logger = logging.getLogger("media-fetch-api")

_DESKTOP_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
_MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.0 Mobile/15E148 Safari/604.1"
)
_DESKTOP_VIEWPORT = {"width": 1280, "height": 800}
_MOBILE_VIEWPORT = {"width": 390, "height": 844}

# Per-platform browser context profiles. Add a platform by adding one entry here.
PROFILES: Dict[str, dict] = {
    "xhs":      {"user_agent": _DESKTOP_UA, "viewport": _DESKTOP_VIEWPORT},
    "douyin":   {"user_agent": _DESKTOP_UA, "viewport": _DESKTOP_VIEWPORT},
    "bilibili": {"user_agent": _DESKTOP_UA, "viewport": _DESKTOP_VIEWPORT},
    "weibo":    {"user_agent": _MOBILE_UA,  "viewport": _MOBILE_VIEWPORT},
    "xueqiu":   {"user_agent": _DESKTOP_UA, "viewport": _DESKTOP_VIEWPORT},
    "toutiao":  {"user_agent": _DESKTOP_UA, "viewport": _DESKTOP_VIEWPORT},
}

# Stealth: hide the automation flag from `navigator.webdriver`.
_WEBDRIVER_PATCH = "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"

_pw = None
_browser: Optional[Browser] = None
_contexts: Dict[str, BrowserContext] = {}


async def get_browser() -> Browser:
    """Get or launch headless Chromium."""
    global _pw, _browser
    if _browser and _browser.is_connected():
        return _browser
    _pw = await async_playwright().start()
    _browser = await _pw.chromium.launch(
        headless=True,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
        ],
    )
    logger.info("browser launched")
    return _browser


def _context_alive(ctx: BrowserContext) -> bool:
    """True if the context is still usable."""
    try:
        ctx.pages  # noqa: B018
        return True
    except Exception:
        return False


async def get_context(platform: str) -> BrowserContext:
    """Get or create a browser context for the given platform with cookies loaded."""
    profile = PROFILES.get(platform)
    if profile is None:
        raise ValueError(f"No browser profile defined for platform: {platform}")

    ctx = _contexts.get(platform)
    if ctx and _context_alive(ctx):
        return ctx

    browser = await get_browser()
    ctx = await browser.new_context(
        user_agent=profile["user_agent"],
        viewport=profile["viewport"],
    )
    await ctx.add_init_script(_WEBDRIVER_PATCH)

    # Load cookies if available
    cookies = cookie_manager.load_cookies(platform)
    if cookies:
        try:
            await ctx.add_cookies(cookies)
            logger.info(f"loaded {len(cookies)} {platform} cookies")
        except Exception as e:
            logger.warning(f"failed to load {platform} cookies: {e}")

    _contexts[platform] = ctx
    return ctx


async def update_platform_cookies(platform: str, cookies: list) -> None:
    """Update cookies for any platform on disk and in the live context."""
    cookie_manager.save_cookies(platform, cookies, source="api")

    # Reload into live context if it exists
    ctx = _contexts.get(platform)
    if ctx:
        try:
            await ctx.add_cookies(cookies)
        except Exception as e:
            logger.warning(f"failed to reload {platform} cookies into context: {e}")


async def close_browser() -> None:
    """Shut down browser and all contexts."""
    global _pw, _browser
    for ctx in _contexts.values():
        try:
            await ctx.close()
        except Exception:
            pass
    _contexts.clear()
    if _browser:
        await _browser.close()
        _browser = None
    if _pw:
        await _pw.stop()
        _pw = None
    logger.info("browser closed")
