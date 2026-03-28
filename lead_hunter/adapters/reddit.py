"""Reddit adapter."""

from __future__ import annotations

from urllib.parse import quote_plus, urljoin, urlparse

from playwright.sync_api import Page

from lead_hunter.adapters.base import BaseAdapter
from lead_hunter.constants import SOURCE_DOMAINS
from lead_hunter.models import SearchResult
from lead_hunter.parsers.date_parser import parse_date
from lead_hunter.parsers.text_normalizer import compact_whitespace

REDDIT_MIRROR_BASE = 'https://redlib.perennialte.ch'
REDDIT_SEARCH_SUBREDDITS = ('GoogleMyBusiness', 'smallbusiness')


class RedditAdapter(BaseAdapter):
    source = 'reddit'
    allowed_domains = SOURCE_DOMAINS[source]
    title_selectors = (
        'h1.post_title',
        'h2.post_title',
        'shreddit-title',
        'h1',
        "[data-test-id='post-content'] h1",
        'a.title',
    )
    body_selectors = (
        'div.post_body .md',
        'div.post_body',
        "[data-click-id='text']",
        "[data-test-id='post-content'] [slot='text-body']",
        '.md',
        'article',
        'main',
    )
    author_selectors = (
        'a.post_author',
        "a[href*='/user/']",
        "[data-testid='post_author_link']",
    )
    time_selectors = (
        'span.created',
        "a[data-click-id='timestamp'] time",
        'time',
    )

    def search(self, keyword: str, limit: int) -> list[SearchResult]:
        for search_url in self._build_search_urls(keyword):
            try:
                with self.browser_manager.open(search_url, prefer_lightpanda=False) as session:
                    results = self.extract_results(session.page)
                    if results:
                        return results[:limit]
            except Exception as exc:
                self.logger.warning('Search failed for %s via %s: %s', self.source, search_url, exc)
        return []

    def open_detail(self, url: str):
        return self.browser_manager.open(self._to_mirror_url(url), prefer_lightpanda=False)

    def parse_detail(self, page: Page) -> dict[str, str]:
        title = self._first_text(page, self.title_selectors)
        body = self._first_text(page, self.body_selectors)
        author_name = self._first_text(page, self.author_selectors)
        created_at = (
            self._first_attr(page, ('span.created',), 'title')
            or self._first_attr(page, self.time_selectors, 'datetime')
            or self._first_text(page, self.time_selectors)
        )
        return {
            'title': title,
            'body': body,
            'author_name': author_name,
            'author_handle': self._derive_author_handle(author_name),
            'created_at_source': parse_date(created_at),
        }

    def _build_search_urls(self, keyword: str) -> list[str]:
        encoded = quote_plus(keyword)
        return [
            f'{REDDIT_MIRROR_BASE}/r/{subreddit}/search?q={encoded}&restrict_sr=on&sort=new'
            for subreddit in REDDIT_SEARCH_SUBREDDITS
        ]

    def extract_results(self, page: Page) -> list[SearchResult]:
        posts = page.locator('div.post')
        results: list[SearchResult] = []
        seen: set[str] = set()
        for index in range(min(posts.count(), 50)):
            post = posts.nth(index)
            try:
                link = post.locator("h2.post_title a[href*='/comments/']").first
                href = link.get_attribute('href') or ''
                title = compact_whitespace(link.inner_text())
                snippet = self._post_preview(post) or title
                source_url = self._to_source_url(urljoin(REDDIT_MIRROR_BASE, href))
            except Exception:
                continue
            if not href or not title or source_url in seen:
                continue
            seen.add(source_url)
            results.append(SearchResult(url=source_url, title=title, snippet=compact_whitespace(snippet)))
        return results

    def _post_preview(self, post) -> str:
        selectors = (
            'div.post_body.post_preview .md',
            'div.post_body .md',
            'div.post_body',
        )
        for selector in selectors:
            try:
                locator = post.locator(selector).first
                if locator.count() > 0:
                    text = compact_whitespace(locator.inner_text())
                    if text:
                        return text
            except Exception:
                continue
        return ''

    def _to_source_url(self, url: str) -> str:
        parsed = urlparse(url)
        if parsed.netloc.endswith('reddit.com'):
            return url
        return f'https://www.reddit.com{parsed.path}'

    def _to_mirror_url(self, url: str) -> str:
        parsed = urlparse(url)
        mirror_host = urlparse(REDDIT_MIRROR_BASE).netloc
        if parsed.netloc == mirror_host:
            return url
        return f'{REDDIT_MIRROR_BASE}{parsed.path}'
