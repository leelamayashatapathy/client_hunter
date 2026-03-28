"""Lightpanda CDP startup and connection helpers."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import time
from typing import Any
from urllib.error import URLError
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen

from playwright.sync_api import Browser, Playwright

from lead_hunter.config import LightpandaSettings


class LightpandaConnectionError(RuntimeError):
    """Raised when Lightpanda cannot be started or connected."""


class LightpandaLauncher:
    def __init__(self, settings: LightpandaSettings, logger: logging.Logger | None = None) -> None:
        self.settings = settings
        self.logger = logger or logging.getLogger(__name__)
        self._browser: Browser | None = None
        self._process: subprocess.Popen[str] | None = None

    def _headers(self) -> dict[str, str] | None:
        if not self.settings.token:
            return None
        return {"Authorization": f"Bearer {self.settings.token}"}

    def _request_headers(self, url: str) -> dict[str, str] | None:
        parsed = urlparse(url)
        if parsed.scheme in {"ws", "wss"}:
            return None
        return self._headers()

    def _endpoint_with_token(self, endpoint: str) -> str:
        if not self.settings.token:
            return endpoint

        parsed = urlparse(endpoint)
        if parsed.scheme not in {"ws", "wss"}:
            return endpoint

        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query.setdefault("token", self.settings.token)
        return urlunparse(parsed._replace(query=urlencode(query)))

    def _version_endpoint(self) -> str:
        return f"http://{self.settings.host}:{self.settings.port}/json/version"

    def _request_json(self, url: str) -> dict[str, Any] | None:
        request = Request(url, headers=self._request_headers(url) or {})
        try:
            with urlopen(request, timeout=3) as response:
                return json.loads(response.read().decode("utf-8"))
        except (OSError, URLError, TimeoutError, json.JSONDecodeError):
            return None

    def resolve_endpoints(self) -> list[str]:
        candidates: list[str] = []
        if self.settings.ws:
            candidates.append(self.settings.ws)

        version_info = self._request_json(self._version_endpoint())
        if version_info and version_info.get("webSocketDebuggerUrl"):
            candidates.append(version_info["webSocketDebuggerUrl"])

        host_port = f"{self.settings.host}:{self.settings.port}"
        if self.settings.mode == "local":
            candidates.extend([f"http://{host_port}", f"ws://{host_port}"])
        else:
            if not self.settings.ws:
                candidates.append(f"ws://{host_port}")

        unique: list[str] = []
        for candidate in candidates:
            if candidate and candidate not in unique:
                unique.append(candidate)
        return unique

    def _is_process_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def is_available(self) -> bool:
        return bool(self.resolve_endpoints())

    def start_local(self) -> None:
        if self.settings.mode != "local":
            return
        if self._is_process_running():
            return

        extra_args = os.getenv("LIGHTPANDA_ARGS", "").split()
        command = [self.settings.binary, "--host", self.settings.host, "--port", str(self.settings.port), *extra_args]
        self.logger.info("Starting Lightpanda with command: %s", command)
        try:
            self._process = subprocess.Popen(command)
        except FileNotFoundError as exc:
            raise LightpandaConnectionError(
                f"Lightpanda executable not found: {self.settings.binary}"
            ) from exc
        self.wait_until_available()

    def wait_until_available(self) -> None:
        deadline = time.time() + self.settings.startup_timeout_sec
        while time.time() < deadline:
            if self._request_json(self._version_endpoint()) or self._can_resolve_socket():
                return
            time.sleep(1)
        raise LightpandaConnectionError("Timed out waiting for Lightpanda CDP endpoint")

    def _can_resolve_socket(self) -> bool:
        if not self.settings.ws:
            return False
        parsed = urlparse(self.settings.ws)
        return bool(parsed.scheme and parsed.netloc)

    def _connect_browser(self, playwright: Playwright, endpoint: str) -> Browser:
        auth_endpoint = self._endpoint_with_token(endpoint)
        headers = self._request_headers(auth_endpoint)
        self.logger.info("Connecting to Lightpanda CDP endpoint: %s", auth_endpoint)
        return playwright.chromium.connect_over_cdp(auth_endpoint, headers=headers)

    def connect(self, playwright: Playwright) -> Browser:
        if self._browser is not None and self._browser.is_connected():
            return self._browser

        errors: list[str] = []
        for endpoint in self.resolve_endpoints():
            try:
                self._browser = self._connect_browser(playwright, endpoint)
                return self._browser
            except Exception as exc:  # pragma: no cover - depends on runtime availability
                errors.append(f"{self._endpoint_with_token(endpoint)}: {exc}")

        if self.settings.mode == "local":
            self.start_local()
            for endpoint in self.resolve_endpoints():
                try:
                    self._browser = self._connect_browser(playwright, endpoint)
                    return self._browser
                except Exception as exc:  # pragma: no cover - depends on runtime availability
                    errors.append(f"{self._endpoint_with_token(endpoint)}: {exc}")

        raise LightpandaConnectionError("; ".join(errors) or "Unable to connect to Lightpanda")

    def close(self) -> None:
        if self._browser is not None:
            try:
                self._browser.close()
            except Exception:  # pragma: no cover - defensive cleanup
                pass
            self._browser = None
        if self._is_process_running():
            assert self._process is not None
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:  # pragma: no cover - defensive cleanup
                self._process.kill()
                self._process.wait(timeout=5)
            self._process = None
