"""Google Business Community adapter."""

from __future__ import annotations

from urllib.parse import quote_plus, urljoin

from playwright.sync_api import Page

from lead_hunter.adapters.base import BaseAdapter
from lead_hunter.constants import SOURCE_DOMAINS
from lead_hunter.models import SearchResult
from lead_hunter.parsers.text_normalizer import compact_whitespace
from lead_hunter.parsers.url_helpers import clean_url


class GoogleBusinessCommunityAdapter(BaseAdapter):
    source = "google_community"
    allowed_domains = SOURCE_DOMAINS[source]
    title_selectors = (
        "h1",
        "[role='heading']",
        "title",
    )
    body_selectors = (
        "article",
        "main",
        "[role='main']",
        ".thread-body",
    )
    author_selectors = (
        "[data-author-name]",
        ".author-name",
        "a[href*='profile']",
    )
    time_selectors = ("time",)

    def _build_search_urls(self, keyword: str) -> list[str]:
        query = quote_plus(keyword)
        return [f"https://support.google.com/business/search?q={query}"]

    def extract_results(self, page: Page) -> list[SearchResult]:
        links = page.locator("a[href*='/business/thread/']")
        results: list[SearchResult] = []
        seen: set[str] = set()
        count = links.count()
        for index in range(min(count, 50)):
            link = links.nth(index)
            href = link.get_attribute("href") or ""
            text = compact_whitespace(link.inner_text())
            url = clean_url(urljoin("https://support.google.com", href))
            if not href or not text or url in seen:
                continue
            seen.add(url)
            results.append(SearchResult(url=url, title=text, snippet=text))
        return results
