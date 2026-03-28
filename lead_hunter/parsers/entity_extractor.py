"""Heuristic entity extraction."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from lead_hunter.parsers.text_normalizer import compact_whitespace
from lead_hunter.parsers.url_helpers import clean_url

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
WEBSITE_RE = re.compile(r"(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+", re.IGNORECASE)
CITY_STATE_RE = re.compile(r"\bin\s+([A-Z][A-Za-z .'-]+),\s*([A-Z]{2}|[A-Z][A-Za-z .'-]+)")
BUSINESS_PATTERNS = [
    re.compile(
        r"(?:my|our)\s+business(?:\s+(?:called|named|is))?\s+([A-Z][A-Za-z0-9&' .-]{2,60}?)(?=,|\s+(?:has|was|is|with)\b|\.|$)",
        re.IGNORECASE,
    ),
    re.compile(r"business name[:\s]+([A-Z][A-Za-z0-9&' .-]{2,60})", re.IGNORECASE),
]
COUNTRIES = ["United States", "USA", "US", "Canada", "United Kingdom", "UK", "India", "Australia"]



def _pick_first(pattern: re.Pattern[str], text: str) -> str:
    match = pattern.search(text)
    return compact_whitespace(match.group(0)) if match else ""



def extract_entities(text: str, source_url: str = "") -> dict[str, str]:
    normalized = compact_whitespace(text)
    website = ""
    website_match = WEBSITE_RE.search(normalized)
    if website_match:
        website = website_match.group(0)
        if not website.startswith("http"):
            website = f"https://{website}"

    if not website and source_url:
        parsed = urlparse(clean_url(source_url))
        if parsed.netloc and all(blocked not in parsed.netloc for blocked in ("reddit.com", "x.com", "twitter.com", "google.com")):
            website = f"{parsed.scheme or 'https'}://{parsed.netloc}"

    business_name = ""
    for pattern in BUSINESS_PATTERNS:
        match = pattern.search(normalized)
        if match:
            business_name = compact_whitespace(match.group(1))
            break

    location_city = ""
    location_state = ""
    location_country = ""
    location_match = CITY_STATE_RE.search(normalized)
    if location_match:
        location_city = compact_whitespace(location_match.group(1))
        location_state = compact_whitespace(location_match.group(2))

    for country in COUNTRIES:
        if country.lower() in normalized.lower():
            location_country = country
            break

    return {
        "website": website,
        "phone": _pick_first(PHONE_RE, normalized),
        "email": _pick_first(EMAIL_RE, normalized),
        "business_name": business_name,
        "location_city": location_city,
        "location_state": location_state,
        "location_country": location_country,
    }
