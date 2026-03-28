"""Tests for config parsing."""

from pathlib import Path

from lead_hunter.config import build_run_config, load_config_file



def test_config_parsing_from_yaml() -> None:
    export_dir = Path("exports")
    export_dir.mkdir(exist_ok=True)
    config_path = export_dir / "test_config.yaml"
    try:
        config_path.write_text(
            """
            sources:
              - reddit
              - x
            keywords:
              - google business profile suspended
              - fake reviews
            limit: 25
            min_score: 55
            output: ./exports/test.xlsx
            """,
            encoding="utf-8",
        )

        loaded = load_config_file(config_path)
        merged = build_run_config(str(config_path), limit=50)

        assert loaded.sources == ["reddit", "x"]
        assert loaded.keywords[0] == "google business profile suspended"
        assert merged.limit == 50
        assert merged.output == "./exports/test.xlsx"
    finally:
        if config_path.exists():
            config_path.unlink()

from lead_hunter.browser.lightpanda_launcher import LightpandaLauncher
from lead_hunter.config import LightpandaSettings


def test_remote_lightpanda_uses_query_token_for_websocket_endpoints() -> None:
    launcher = LightpandaLauncher(
        LightpandaSettings(mode='remote', ws='wss://example.lightpanda.io/ws', token='secret-token')
    )

    endpoint = launcher._endpoint_with_token('wss://example.lightpanda.io/ws')

    assert endpoint == 'wss://example.lightpanda.io/ws?token=secret-token'
    assert launcher._request_headers(endpoint) is None


def test_remote_lightpanda_preserves_existing_query_token() -> None:
    launcher = LightpandaLauncher(
        LightpandaSettings(
            mode='remote',
            ws='wss://example.lightpanda.io/ws?token=existing-token',
            token='secret-token',
        )
    )

    endpoint = launcher._endpoint_with_token('wss://example.lightpanda.io/ws?token=existing-token')

    assert endpoint == 'wss://example.lightpanda.io/ws?token=existing-token'

from lead_hunter.browser.browser_manager import BrowserSession


class _ExplodingContext:
    def close(self) -> None:
        raise RuntimeError('already closed')


def test_browser_session_close_ignores_already_closed_contexts() -> None:
    session = BrowserSession(runtime='lightpanda', browser=None, context=_ExplodingContext(), page=None)

    session.close()

from lead_hunter.browser.browser_manager import BrowserManager


class _FakePage:
    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail

    def set_default_timeout(self, timeout_ms: int) -> None:
        return None

    def goto(self, url: str, wait_until: str = 'domcontentloaded', timeout: int = 0) -> None:
        if self.should_fail:
            raise RuntimeError('lightpanda navigation failed')


class _FakeContextOk:
    def __init__(self, should_fail: bool = False) -> None:
        self.page = _FakePage(should_fail=should_fail)

    def add_init_script(self, script: str) -> None:
        return None

    def new_page(self):
        return self.page

    def close(self) -> None:
        return None


class _FakeBrowserOk:
    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail

    def new_context(self, **kwargs):
        return _FakeContextOk(should_fail=self.should_fail)


def test_browser_manager_disables_lightpanda_after_navigation_failure() -> None:
    manager = BrowserManager(LightpandaSettings(mode='remote', ws='wss://example.test/ws', token='token'))
    manager.playwright = object()
    manager.lightpanda.connect = lambda playwright: _FakeBrowserOk(should_fail=True)
    manager.chromium.connect = lambda playwright: _FakeBrowserOk(should_fail=False)

    first_session = manager.open('https://example.com')
    second_session = manager.open('https://example.org')

    assert first_session.runtime == 'chromium'
    assert second_session.runtime == 'chromium'
    assert manager._lightpanda_disabled_reason == 'lightpanda navigation failed'
