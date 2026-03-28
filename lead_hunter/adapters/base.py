"""Base adapter implementation."""

from __future__ import annotations

import logging
import re
from abc import ABC
from urllib.parse import quote_plus

from playwright.sync_api import Page

from lead_hunter.browser.browser_manager import BrowserManager, BrowserSession
from lead_hunter.constants import SEARCH_ENGINE_TEMPLATE, SOURCE_SITE_FILTERS
from lead_hunter.models import SearchResult, utcnow_iso
from lead_hunter.parsers.date_parser import parse_date
from lead_hunter.parsers.html_cleaner import clean_html
from lead_hunter.parsers.text_normalizer import compact_whitespace
from lead_hunter.parsers.url_helpers import clean_url, domain_matches, extract_post_id

BING_SEARCH_TEMPLATE = "https://www.bing.com/search?q={query}"


class BaseAdapter(ABC):
    source: str = ""
    allowed_domains: tuple[str, ...] = ()
    title_selectors: tuple[str, ...] = ("h1", "title")
    body_selectors: tuple[str, ...] = ("article", "main", "body")
    author_selectors: tuple[str, ...] = ()
    time_selectors: tuple[str, ...] = ("time",)

    def __init__(self, browser_manager: BrowserManager, logger: logging.Logger | None = None) -> None:
        self.browser_manager = browser_manager
        self.logger = logger or logging.getLogger(f"{__name__}.{self.source}")

    def search(self, keyword: str, limit: int) -> list[SearchResult]:
        for search_url in self._build_search_urls(keyword):
            try:
                with self.browser_manager.open(search_url) as session:
                    if self._is_search_blocked(session.page):
                        self.logger.warning("Search engine blocked results for %s: %s", self.source, search_url)
                        continue
                    results = self.extract_results(session.page)
                    if results:
                        return results[:limit]
            except Exception as exc:
                self.logger.warning("Search failed for %s via %s: %s", self.source, search_url, exc)
        return []

    def extract_results(self, page: Page) -> list[SearchResult]:
        results = self._extract_serp_results(page)
        if results:
            return results

        items = page.eval_on_selector_all(
            "a[href]",
            "els => els.map(el => ({href: el.href || '', text: (el.innerText || el.textContent || '').trim()}))",
        )
        fallback: list[SearchResult] = []
        seen: set[str] = set()
        for item in items:
            record = self._build_result(item.get("href", ""), item.get("text", ""), item.get("text", ""))
            if record is None or record.url in seen:
                continue
            seen.add(record.url)
            fallback.append(record)
        return fallback

    def open_detail(self, url: str) -> BrowserSession:
        return self.browser_manager.open(clean_url(url))

    def parse_detail(self, page: Page) -> dict[str, str]:
        title = self._first_text(page, self.title_selectors)
        body = self._first_text(page, self.body_selectors)
        if not body:
            body = self._meta_content(page, "description")
        author_name = self._first_text(page, self.author_selectors)
        created_at = self._first_attr(page, self.time_selectors, "datetime") or self._first_text(page, self.time_selectors)
        return {
            "title": title,
            "body": body,
            "author_name": author_name,
            "author_handle": self._derive_author_handle(author_name),
            "created_at_source": parse_date(created_at),
        }

    def normalize(self, raw: dict[str, str]) -> dict[str, object]:
        source_url = clean_url(raw.get("source_url") or raw.get("url") or "")
        title = compact_whitespace(clean_html(raw.get("title", "")))
        body = compact_whitespace(clean_html(raw.get("body", "")))
        return {
            "source": self.source,
            "source_url": source_url,
            "external_post_id": raw.get("external_post_id") or extract_post_id(source_url),
            "title": title,
            "body": body,
            "author_name": compact_whitespace(raw.get("author_name", "")),
            "author_handle": compact_whitespace(raw.get("author_handle", "")),
            "created_at_source": raw.get("created_at_source", ""),
            "scraped_at": utcnow_iso(),
            "keyword_matched": raw.get("keyword", ""),
        }

    def run(self, keyword: str, limit: int) -> list[dict[str, object]]:
        leads: list[dict[str, object]] = []
        search_results = self.search(keyword, limit)
        for item in search_results[:limit]:
            payload = {
                "keyword": keyword,
                "url": item.url,
                "source_url": item.url,
                "title": item.title,
                "body": item.snippet,
            }
            try:
                with self.open_detail(item.url) as session:
                    detail = self.parse_detail(session.page)
                    payload.update({key: value for key, value in detail.items() if value})
            except Exception as exc:  # pragma: no cover - depends on live pages
                self.logger.warning("Detail parse failed for %s: %s", item.url, exc)
            leads.append(self.normalize(payload))
        return leads

    def _build_search_urls(self, keyword: str) -> list[str]:
        site_filter = SOURCE_SITE_FILTERS[self.source]
        query = quote_plus(f"{site_filter} {keyword}")
        return [
            SEARCH_ENGINE_TEMPLATE.format(query=query),
            BING_SEARCH_TEMPLATE.format(query=query),
        ]

    def _extract_serp_results(self, page: Page) -> list[SearchResult]:
        selectors = [
            ("li.b_algo", "h2 a", ".b_caption p"),
            (".result.results_links_deep", ".result__title a", ".result__snippet"),
            (".web-result", "a", ".description"),
        ]
        results: list[SearchResult] = []
        seen: set[str] = set()
        for container_selector, link_selector, snippet_selector in selectors:
            try:
                containers = page.locator(container_selector)
                count = containers.count()
            except Exception:
                continue
            if count == 0:
                continue
            for index in range(min(count, 50)):
                container = containers.nth(index)
                try:
                    href = container.locator(link_selector).first.get_attribute("href") or ""
                    title = container.locator(link_selector).first.inner_text()
                    snippet_locator = container.locator(snippet_selector).first
                    snippet = snippet_locator.inner_text() if snippet_locator.count() > 0 else title
                except Exception:
                    continue
                record = self._build_result(href, title, snippet)
                if record is None or record.url in seen:
                    continue
                seen.add(record.url)
                results.append(record)
            if results:
                return results
        return []

    def _build_result(self, href: str, title: str, snippet: str) -> SearchResult | None:
        url = clean_url(href)
        title_text = compact_whitespace(title)
        snippet_text = compact_whitespace(snippet)
        if not url or not title_text or not domain_matches(url, self.allowed_domains):
            return None
        return SearchResult(url=url, title=title_text, snippet=snippet_text)

    def _is_search_blocked(self, page: Page) -> bool:
        try:
            page_text = compact_whitespace(page.locator("body").inner_text()).lower()
        except Exception:
            return False
        blocked_markers = (
            "unfortunately, bots use duckduckgo too",
            "select all squares containing a duck",
            "please verify you are a human",
            "detected unusual traffic",
            "one last step",
            "solve the challenge below to continue",
            "you've been blocked by network security",
            "file a ticket below",
        )
        return any(marker in page_text for marker in blocked_markers)

    def _first_text(self, page: Page, selectors: tuple[str, ...]) -> str:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if locator.count() > 0:
                    text = compact_whitespace(locator.inner_text())
                    if text:
                        return text
            except Exception:
                continue
        return ""

    def _first_attr(self, page: Page, selectors: tuple[str, ...], attribute: str) -> str:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if locator.count() > 0:
                    value = locator.get_attribute(attribute)
                    if value:
                        return compact_whitespace(value)
            except Exception:
                continue
        return ""

    def _meta_content(self, page: Page, name: str) -> str:
        selectors = (
            f'meta[name="{name}"]',
            f'meta[property="og:{name}"]',
            f'meta[property="twitter:{name}"]',
        )
        return self._first_attr(page, selectors, "content")

    def _derive_author_handle(self, author_name: str) -> str:
        if not author_name:
            return ""
        if author_name.startswith(("@", "u/", "r/")):
            return author_name
        slug = re.sub(r"\s+", "", author_name)
        return f"@{slug}" if slug else ""
