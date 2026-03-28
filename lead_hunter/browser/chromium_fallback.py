"""Chromium fallback runtime."""

from __future__ import annotations

import logging

from playwright.sync_api import Browser, Playwright


class ChromiumFallback:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or logging.getLogger(__name__)
        self._browser: Browser | None = None

    def connect(self, playwright: Playwright) -> Browser:
        if self._browser is not None and self._browser.is_connected():
            return self._browser
        self.logger.info("Launching Chromium fallback")
        self._browser = playwright.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        return self._browser

    def close(self) -> None:
        if self._browser is not None:
            try:
                self._browser.close()
            except Exception:  # pragma: no cover - defensive cleanup
                pass
            self._browser = None
