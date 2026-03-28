"""Tests for source adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from lead_hunter.adapters.google_business_community import GoogleBusinessCommunityAdapter
from lead_hunter.adapters.reddit import REDDIT_MIRROR_BASE, RedditAdapter
from lead_hunter.adapters.x_twitter import NITTER_SEARCH_BASE, XTwitterAdapter
from lead_hunter.config import RunConfig
from lead_hunter.services.runner import LeadHunterRunner


@dataclass
class FakeNode:
    text: str = ''
    attrs: dict[str, str] = field(default_factory=dict)
    children: dict[str, list['FakeNode']] = field(default_factory=dict)

    def locator(self, selector: str) -> 'FakeLocator':
        return FakeLocator(self.children.get(selector, []))

    def count(self) -> int:
        return 1

    def inner_text(self) -> str:
        return self.text

    def get_attribute(self, name: str) -> str | None:
        return self.attrs.get(name)


class FakeLocator:
    def __init__(self, nodes: list[FakeNode]) -> None:
        self.nodes = nodes

    @property
    def first(self) -> FakeNode | 'FakeEmptyNode':
        return self.nodes[0] if self.nodes else FakeEmptyNode()

    def count(self) -> int:
        return len(self.nodes)

    def nth(self, index: int) -> FakeNode:
        return self.nodes[index]

    def inner_text(self) -> str:
        return self.first.inner_text() if self.count() > 0 else ''


class FakeEmptyNode(FakeNode):
    def __init__(self) -> None:
        super().__init__()

    def count(self) -> int:
        return 0

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator([])


class FakePage:
    def __init__(self, selectors: dict[str, list[FakeNode]], title: str = '') -> None:
        self.selectors = selectors
        self._title = title

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(self.selectors.get(selector, []))

    def eval_on_selector_all(self, selector: str, script: str) -> list[dict[str, str]]:
        return []

    def title(self) -> str:
        return self._title

    def wait_for_selector(self, selector: str, timeout: int = 0) -> None:
        if selector not in self.selectors or not self.selectors[selector]:
            raise RuntimeError(f'missing selector: {selector}')

    def wait_for_timeout(self, timeout_ms: int) -> None:
        return None


@dataclass
class FakeSession:
    page: FakePage

    def close(self) -> None:
        return None

    def __enter__(self) -> 'FakeSession':
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


class FakeBrowserManager:
    def __init__(self, pages_by_url: dict[str, FakePage]) -> None:
        self.pages_by_url = pages_by_url
        self.opened_urls: list[str] = []

    def open(self, url: str, *args: Any, **kwargs: Any) -> FakeSession:
        self.opened_urls.append(url)
        return FakeSession(self.pages_by_url[url])


def test_reddit_adapter_uses_redlib_search_and_mirror_detail() -> None:
    search_url = f'{REDDIT_MIRROR_BASE}/r/GoogleMyBusiness/search?q=ownership+conflict&restrict_sr=on&sort=new'
    source_url = 'https://www.reddit.com/r/GoogleMyBusiness/comments/abc123/ownership_conflict/'
    mirror_detail_url = f'{REDDIT_MIRROR_BASE}/r/GoogleMyBusiness/comments/abc123/ownership_conflict/'
    search_page = FakePage(
        {
            'div.post': [
                FakeNode(
                    children={
                        "h2.post_title a[href*='/comments/']": [
                            FakeNode(text='Ownership conflict on my listing', attrs={'href': '/r/GoogleMyBusiness/comments/abc123/ownership_conflict/'})
                        ],
                        'div.post_body.post_preview .md': [FakeNode(text='My business listing has an ownership conflict.')],
                    }
                )
            ]
        }
    )
    detail_page = FakePage(
        {
            'h1.post_title': [FakeNode(text='Ownership conflict on my listing')],
            'div.post_body .md': [FakeNode(text='Please help recover access to my business listing.')],
            'a.post_author': [FakeNode(text='u/listing_owner')],
            'span.created': [FakeNode(text='29d ago', attrs={'title': '2026-03-20T12:00:00Z'})],
        }
    )

    adapter = RedditAdapter(FakeBrowserManager({search_url: search_page, mirror_detail_url: detail_page}))

    leads = adapter.run('ownership conflict', 1)

    assert len(leads) == 1
    assert leads[0]['source'] == 'reddit'
    assert leads[0]['source_url'] == source_url
    assert leads[0]['title'] == 'Ownership conflict on my listing'
    assert leads[0]['body'] == 'Please help recover access to my business listing.'
    assert leads[0]['author_handle'] == 'u/listing_owner'
    assert leads[0]['created_at_source'] == '2026-03-20T12:00:00+00:00'


def test_x_adapter_builds_lead_from_nitter_search_results() -> None:
    search_url = f'{NITTER_SEARCH_BASE}/search?f=tweets&q=%22fake+google+support+call%22'
    search_page = FakePage(
        {
            'div.timeline-item': [
                FakeNode(
                    children={
                        '.tweet-date a': [
                            FakeNode(
                                text='14 Sep 2025',
                                attrs={
                                    'href': '/localbizhelp/status/1234567890#m',
                                    'title': 'Sep 14, 2025 8:51 PM UTC',
                                },
                            )
                        ],
                        'div.tweet-content': [FakeNode(text='Fake Google support keeps calling our business.')],
                        '.fullname': [FakeNode(text='Local Biz Help')],
                        '.username': [FakeNode(text='@localbizhelp')],
                    }
                )
            ]
        }
    )

    adapter = XTwitterAdapter(FakeBrowserManager({search_url: search_page}))

    leads = adapter.run('fake google support call', 1)

    assert len(leads) == 1
    assert leads[0]['source'] == 'x'
    assert leads[0]['source_url'] == 'https://x.com/localbizhelp/status/1234567890'
    assert leads[0]['title'] == 'Local Biz Help on X'
    assert leads[0]['body'] == 'Fake Google support keeps calling our business.'
    assert leads[0]['author_name'] == 'Local Biz Help'
    assert leads[0]['author_handle'] == '@localbizhelp'
    assert leads[0]['created_at_source'] == '2025-09-14T20:51:00+00:00'


def test_google_community_adapter_extracts_thread_results_and_detail() -> None:
    search_url = 'https://support.google.com/business/search?q=verification+failed'
    detail_url = 'https://support.google.com/business/thread/987654321/verification-failed'
    search_page = FakePage(
        {
            "a[href*='/business/thread/']": [
                FakeNode(text='Verification failed for my business', attrs={'href': '/business/thread/987654321/verification-failed'})
            ]
        }
    )
    detail_page = FakePage(
        {
            'h1': [FakeNode(text='Verification failed for my business')],
            'article': [FakeNode(text='Our storefront video verification keeps failing.')],
            '[data-author-name]': [FakeNode(text='Business Owner')],
            'time': [FakeNode(attrs={'datetime': '2026-03-18T09:30:00Z'})],
        }
    )

    adapter = GoogleBusinessCommunityAdapter(FakeBrowserManager({search_url: search_page, detail_url: detail_page}))

    leads = adapter.run('verification failed', 1)

    assert len(leads) == 1
    assert leads[0]['source'] == 'google_community'
    assert leads[0]['source_url'] == detail_url
    assert leads[0]['title'] == 'Verification failed for my business'
    assert leads[0]['body'] == 'Our storefront video verification keeps failing.'
    assert leads[0]['author_handle'] == '@BusinessOwner'
    assert leads[0]['created_at_source'] == '2026-03-18T09:30:00+00:00'


def test_runner_invokes_all_configured_sources(monkeypatch) -> None:
    calls: list[tuple[str, str, int]] = []
    payloads = {
        'reddit': {
            'title': 'Reddit business recovery case',
            'body': 'Reddit owner reports suspended storefront and lost calls.',
        },
        'x': {
            'title': 'X complaint about fake support',
            'body': 'X post describes scammers impersonating Google support by phone.',
        },
        'google_community': {
            'title': 'Google community verification failure',
            'body': 'Support thread about video verification failing for a business profile.',
        },
    }

    class FakeAdapter:
        source = ''

        def __init__(self, browser_manager, logger=None) -> None:
            return None

        def run(self, keyword: str, limit: int) -> list[dict[str, object]]:
            calls.append((self.source, keyword, limit))
            payload = payloads[self.source]
            return [
                {
                    'source': self.source,
                    'source_url': f'https://example.com/{self.source}/{keyword.replace(" ", "-")}',
                    'title': payload['title'],
                    'body': payload['body'],
                    'keyword': keyword,
                }
            ]

    class FakeRedditAdapter(FakeAdapter):
        source = 'reddit'

    class FakeXAdapter(FakeAdapter):
        source = 'x'

    class FakeGoogleAdapter(FakeAdapter):
        source = 'google_community'

    class FakeBrowserManagerContext:
        def __init__(self, settings, logger=None) -> None:
            return None

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def test_runtimes(self) -> dict[str, str]:
            return {'chromium': 'ok'}

    monkeypatch.setattr(
        'lead_hunter.services.runner.ADAPTERS',
        {
            'reddit': FakeRedditAdapter,
            'x': FakeXAdapter,
            'google_community': FakeGoogleAdapter,
        },
    )
    monkeypatch.setattr('lead_hunter.services.runner.BrowserManager', FakeBrowserManagerContext)

    config = RunConfig(
        sources=['reddit', 'x', 'google_community'],
        keywords=['ownership conflict'],
        limit=3,
        min_score=0,
    )

    leads, metadata = LeadHunterRunner(config).run()

    assert sorted(source for source, _, _ in calls) == ['google_community', 'reddit', 'x']
    assert {lead.source for lead in leads} == {'reddit', 'x', 'google_community'}
    assert metadata.total_records_scraped == 3
    assert metadata.counts_by_source == {'reddit': 1, 'x': 1, 'google_community': 1}


def test_base_adapter_detects_challenge_and_block_pages() -> None:
    adapter = RedditAdapter(FakeBrowserManager({}))
    blocked_page = FakePage({'body': [FakeNode(text='One last step. Please solve the challenge below to continue.')]})
    reddit_block_page = FakePage({'body': [FakeNode(text="You've been blocked by network security. File a ticket below.")]})

    assert adapter._is_search_blocked(blocked_page) is True
    assert adapter._is_search_blocked(reddit_block_page) is True


def test_x_adapter_rejects_non_status_urls() -> None:
    adapter = XTwitterAdapter(FakeBrowserManager({}))

    assert adapter._build_result('https://help.x.com/en/safety-and-security/fake-x-emails', 'Help', 'Help') is None
    assert adapter._build_result('https://x.com/localbizhelp/status/1234567890', 'Post', 'Snippet') is not None
