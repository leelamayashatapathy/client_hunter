"""Application constants."""

from __future__ import annotations

from typing import Final

DEFAULT_SOURCES: Final[list[str]] = ["reddit", "x", "google_community"]
DEFAULT_KEYWORDS: Final[list[str]] = [
    "google business profile suspended",
    "business listing scam",
    "fake google support call",
    "ownership conflict",
    "fake reviews",
]

SEARCH_ENGINE_TEMPLATE: Final[str] = "https://html.duckduckgo.com/html/?q={query}"
DEFAULT_TIMEOUT_MS: Final[int] = 45000
DEFAULT_MIN_SCORE: Final[int] = 40
DEFAULT_LIMIT: Final[int] = 100

LEADS_SHEET_COLUMNS: Final[list[str]] = [
    "Priority Band",
    "Lead Score",
    "Source",
    "Keyword Matched",
    "Incident Type",
    "Urgency",
    "Owner Intent",
    "Business Name",
    "Website",
    "Phone",
    "Email",
    "City",
    "State",
    "Country",
    "Title",
    "Body",
    "AI Summary",
    "Evidence Snippets",
    "Source URL",
    "Author Name",
    "Author Handle",
    "Created At Source",
    "Scraped At",
    "Confidence Score",
    "Duplicate Flag",
]

POSITIVE_SCORE_RULES: Final[dict[str, int]] = {
    "my business": 12,
    "our business": 10,
    "my listing": 12,
    "suspend": 10,
    "ownership": 10,
    "hijack": 14,
    "fake review": 12,
    "scam call": 12,
    "help": 8,
    "lost calls": 12,
    "lost leads": 12,
    "lost revenue": 14,
}

NEGATIVE_SCORE_RULES: Final[dict[str, int]] = {
    "seo": -10,
    "student": -12,
    "research": -8,
    "rant": -8,
    "resolved": -15,
    "customer": -10,
    "consumer": -10,
}

SOURCE_DOMAINS: Final[dict[str, tuple[str, ...]]] = {
    "reddit": ("reddit.com", "www.reddit.com", "old.reddit.com"),
    "x": (
        "x.com",
        "www.x.com",
        "twitter.com",
        "www.twitter.com",
        "mobile.twitter.com",
    ),
    "google_community": (
        "support.google.com",
        "support.google.com/business",
    ),
}

SOURCE_SITE_FILTERS: Final[dict[str, str]] = {
    "reddit": "site:reddit.com",
    "x": "site:x.com OR site:twitter.com",
    "google_community": "site:support.google.com/business/thread",
}

INCIDENT_PATTERNS: Final[dict[str, tuple[str, ...]]] = {
    "profile_suspended": ("profile suspended", "listing suspended", "suspended"),
    "ownership_conflict": ("ownership conflict", "owner conflict", "transfer ownership", "primary owner"),
    "unauthorized_edit": ("unauthorized edit", "someone changed", "edited my profile", "changed our hours"),
    "fake_reviews": ("fake review", "spam review", "negative review"),
    "review_extortion": ("review extortion", "remove review for money", "pay to remove review"),
    "fake_listing": ("fake listing", "fraudulent listing", "fake profile"),
    "impersonation": ("impersonat", "pretending to be", "fake support"),
    "verification_failure": ("verification failed", "verify", "postcard", "video verification"),
    "duplicate_profile_issue": ("duplicate listing", "duplicate profile", "duplicate business"),
    "business_listing_scam": ("business listing scam", "directory scam", "listing scam"),
    "scam_call_or_fake_support": ("fake support", "scam call", "google support call", "called pretending"),
    "account_compromise": ("hacked", "account compromise", "account was taken", "locked out"),
    "listing_visibility_drop": ("not showing", "visibility dropped", "ranking dropped", "disappeared from maps"),
}

OWNER_INTENT_PATTERNS: Final[dict[str, tuple[str, ...]]] = {
    "active_help_request": ("please help", "need help", "how do i fix", "what can i do", "can anyone help"),
    "frustration_no_help_request": ("frustrated", "angry", "no response", "support is useless"),
    "research_only": ("research", "curious", "question for a project"),
    "warning_others": ("warning others", "be careful", "psa", "heads up"),
    "agency_discussion": ("client account", "agency", "for our client"),
    "consumer_only": ("as a customer", "i visited", "consumer"),
}

URGENCY_PATTERNS: Final[dict[str, tuple[str, ...]]] = {
    "critical": ("lost revenue", "can not access", "business shut down", "urgent", "asap"),
    "high": ("lost calls", "lost leads", "suspended", "hijacked", "fake reviews"),
    "medium": ("ownership issue", "verification", "duplicate"),
    "low": ("research", "discussion", "general question"),
}
