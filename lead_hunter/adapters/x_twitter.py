"""X / Twitter adapter."""

from __future__ import annotations

import re
from urllib.parse import quote_plus, urljoin, urlparse

from playwright.sync_api import Page

from lead_hunter.adapters.base import BaseAdapter
from lead_hunter.constants import SOURCE_DOMAINS
from lead_hunter.models import SearchResult
from lead_hunter.parsers.date_parser import parse_date
from lead_hunter.parsers.text_normalizer import compact_whitespace

NITTER_SEARCH_BASE = 'https://nitter.tiekoetter.com'


class XTwitterAdapter(BaseAdapter):
    source = 'x'
    allowed_domains = SOURCE_DOMAINS[source]
    title_selectors = ('article', 'h1', 'title')
    body_selectors = (
        "div[data-testid='tweetText']",
        'div.tweet-content',
        'article',
        'main',
    )
    author_selectors = ('[data-testid="User-Name"]', '.fullname', 'title')
    time_selectors = ('time', '.tweet-date a', 'span.tweet-date')

    def _build_result(self, href: str, title: str, snippet: str) -> SearchResult | None:
        record = super()._build_result(href, title, snippet)
        if record is None:
            return None

        path = urlparse(record.url).path.lower()
        if '/status/' not in path:
            return None
        return record

    def run(self, keyword: str, limit: int) -> list[dict[str, object]]:
        search_url = self._build_nitter_search_url(keyword)
        leads: list[dict[str, object]] = []
        try:
            with self.browser_manager.open(search_url, prefer_lightpanda=False, timeout_ms=120000) as session:
                page = session.page
                try:
                    page.wait_for_selector('div.timeline-item', timeout=45000)
                except Exception:
                    page.wait_for_timeout(5000)

                items = page.locator('div.timeline-item')
                for index in range(min(items.count(), limit)):
                    item = items.nth(index)
                    payload = self._build_search_payload(item, keyword)
                    if payload is None:
                        continue
                    leads.append(self.normalize(payload))
        except Exception as exc:
            self.logger.warning('Search failed for %s via %s: %s', self.source, search_url, exc)
        return leads

    def parse_detail(self, page: Page) -> dict[str, str]:
        title = self._meta_content(page, 'title') or self._first_text(page, self.title_selectors)
        body = self._meta_content(page, 'description') or self._first_text(page, self.body_selectors)
        page_title = compact_whitespace(page.title())
        author_name = self._first_text(page, self.author_selectors)
        if not author_name and page_title:
            match = re.match(r'(.+?) on X', page_title)
            if match:
                author_name = compact_whitespace(match.group(1))
        created_at = self._first_attr(page, self.time_selectors, 'datetime') or self._first_text(page, self.time_selectors)
        return {
            'title': compact_whitespace(title or page_title),
            'body': compact_whitespace(body),
            'author_name': author_name,
            'author_handle': self._derive_author_handle(author_name),
            'created_at_source': parse_date(created_at),
        }

    def _build_nitter_search_url(self, keyword: str) -> str:
        query = quote_plus(f'"{keyword}"')
        return f'{NITTER_SEARCH_BASE}/search?f=tweets&q={query}'

    def _build_search_payload(self, item, keyword: str) -> dict[str, str] | None:
        try:
            date_link = item.locator('.tweet-date a').first
            href = date_link.get_attribute('href') or ''
            body = compact_whitespace(item.locator('div.tweet-content').first.inner_text())
            author_name = compact_whitespace(item.locator('.fullname').first.inner_text())
            author_handle = compact_whitespace(item.locator('.username').first.inner_text())
            created_at = compact_whitespace((date_link.get_attribute('title') or date_link.inner_text()).replace('?', ' '))
        except Exception:
            return None

        source_url = self._to_source_url(urljoin(NITTER_SEARCH_BASE, href))
        if not href or '/status/' not in source_url or not body:
            return None

        title = compact_whitespace(f'{author_name} on X') if author_name else 'X post'
        return {
            'keyword': keyword,
            'source_url': source_url,
            'title': title,
            'body': body,
            'author_name': author_name,
            'author_handle': author_handle,
            'created_at_source': parse_date(created_at),
        }

    def _to_source_url(self, url: str) -> str:
        parsed = urlparse(url)
        path = parsed.path
        if parsed.netloc.endswith('x.com') or parsed.netloc.endswith('twitter.com'):
            return f'https://x.com{path}'
        return f'https://x.com{path}'
