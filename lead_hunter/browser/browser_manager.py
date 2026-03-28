"""Browser manager with Lightpanda default and Chromium fallback."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from lead_hunter.browser.chromium_fallback import ChromiumFallback
from lead_hunter.browser.lightpanda_launcher import LightpandaConnectionError, LightpandaLauncher
from lead_hunter.config import LightpandaSettings
from lead_hunter.constants import DEFAULT_TIMEOUT_MS

STEALTH_USER_AGENT = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36'
)
STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
Object.defineProperty(navigator, 'platform', { get: () => 'Win32' });
window.chrome = window.chrome || { runtime: {} };
"""


@dataclass
class BrowserSession:
    runtime: str
    browser: Browser
    context: BrowserContext
    page: Page

    def close(self) -> None:
        try:
            self.context.close()
        except Exception:
            pass

    def __enter__(self) -> "BrowserSession":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


class BrowserManager:
    def __init__(self, settings: LightpandaSettings, logger: logging.Logger | None = None) -> None:
        self.settings = settings
        self.logger = logger or logging.getLogger(__name__)
        self.playwright: Playwright | None = None
        self.lightpanda = LightpandaLauncher(settings, self.logger)
        self.chromium = ChromiumFallback(self.logger)
        self._lightpanda_disabled_reason: str | None = None

    def start(self) -> "BrowserManager":
        if self.playwright is None:
            self.playwright = sync_playwright().start()
        return self

    def close(self) -> None:
        self.lightpanda.close()
        self.chromium.close()
        if self.playwright is not None:
            self.playwright.stop()
            self.playwright = None

    def __enter__(self) -> "BrowserManager":
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _disable_lightpanda(self, exc: Exception) -> None:
        self._lightpanda_disabled_reason = str(exc)
        self.logger.warning("Disabling Lightpanda for this run and falling back to Chromium: %s", exc)

    def _get_browser(self, runtime: str) -> Browser:
        if self.playwright is None:
            self.start()
        assert self.playwright is not None
        if runtime == "lightpanda":
            if self._lightpanda_disabled_reason is not None:
                raise LightpandaConnectionError(self._lightpanda_disabled_reason)
            try:
                return self.lightpanda.connect(self.playwright)
            except Exception as exc:
                self._disable_lightpanda(exc)
                raise LightpandaConnectionError(str(exc)) from exc
        return self.chromium.connect(self.playwright)

    def _create_session(self, runtime: str) -> BrowserSession:
        try:
            browser = self._get_browser(runtime)
            context_options = {
                'ignore_https_errors': True,
                'user_agent': STEALTH_USER_AGENT,
                'viewport': {'width': 1366, 'height': 768},
                'extra_http_headers': {'Accept-Language': 'en-US,en;q=0.9'},
            }
            if runtime != 'lightpanda':
                context_options['locale'] = 'en-US'
            context = browser.new_context(**context_options)
            context.add_init_script(STEALTH_INIT_SCRIPT)
            page = context.new_page()
            page.set_default_timeout(DEFAULT_TIMEOUT_MS)
            return BrowserSession(runtime=runtime, browser=browser, context=context, page=page)
        except Exception as exc:
            if runtime == "lightpanda":
                self._disable_lightpanda(exc)
                raise LightpandaConnectionError(str(exc)) from exc
            raise

    def open(
        self,
        url: str,
        *,
        wait_until: str = "domcontentloaded",
        timeout_ms: int = DEFAULT_TIMEOUT_MS,
        prefer_lightpanda: bool = True,
        allow_fallback: bool = True,
    ) -> BrowserSession:
        runtimes = ["lightpanda", "chromium"] if prefer_lightpanda and allow_fallback else ["chromium"]
        if not prefer_lightpanda:
            runtimes = ["chromium"]

        errors: list[str] = []
        for runtime in runtimes:
            try:
                session = self._create_session(runtime)
            except Exception as exc:
                errors.append(f"{runtime}: {exc}")
                continue
            try:
                session.page.goto(url, wait_until=wait_until, timeout=timeout_ms)
                return session
            except Exception as exc:
                if runtime == "lightpanda":
                    self._disable_lightpanda(exc)
                errors.append(f"{runtime}: {exc}")
                session.close()

        raise RuntimeError(f"Failed to open {url}: {'; '.join(errors)}")

    def test_runtimes(self) -> dict[str, str]:
        report: dict[str, str] = {}
        for runtime in ("lightpanda", "chromium"):
            try:
                session = self._create_session(runtime)
                try:
                    session.page.goto("data:text/html,<html><title>ok</title><body>ok</body></html>")
                    report[runtime] = "ok"
                finally:
                    session.close()
            except Exception as exc:
                report[runtime] = f"error: {exc}"
        return report
