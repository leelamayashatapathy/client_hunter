"""Pydantic models for leads and jobs."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field



def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()



def priority_band_from_score(score: int) -> str:
    if score >= 80:
        return "priority"
    if score >= 60:
        return "qualified"
    if score >= 40:
        return "watch"
    return "ignore"


class IncidentType(str, Enum):
    PROFILE_SUSPENDED = "profile_suspended"
    OWNERSHIP_CONFLICT = "ownership_conflict"
    UNAUTHORIZED_EDIT = "unauthorized_edit"
    FAKE_REVIEWS = "fake_reviews"
    REVIEW_EXTORTION = "review_extortion"
    FAKE_LISTING = "fake_listing"
    IMPERSONATION = "impersonation"
    VERIFICATION_FAILURE = "verification_failure"
    DUPLICATE_PROFILE_ISSUE = "duplicate_profile_issue"
    BUSINESS_LISTING_SCAM = "business_listing_scam"
    SCAM_CALL_OR_FAKE_SUPPORT = "scam_call_or_fake_support"
    ACCOUNT_COMPROMISE = "account_compromise"
    LISTING_VISIBILITY_DROP = "listing_visibility_drop"
    OTHER = "other"


class OwnerIntent(str, Enum):
    ACTIVE_HELP_REQUEST = "active_help_request"
    FRUSTRATION_NO_HELP_REQUEST = "frustration_no_help_request"
    RESEARCH_ONLY = "research_only"
    WARNING_OTHERS = "warning_others"
    AGENCY_DISCUSSION = "agency_discussion"
    CONSUMER_ONLY = "consumer_only"
    UNCLEAR = "unclear"


class UrgencyLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SearchResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    url: str
    title: str = ""
    snippet: str = ""
    keyword: str = ""


class LeadRecord(BaseModel):
    model_config = ConfigDict(use_enum_values=True, extra="ignore")

    source: str
    source_url: str
    external_post_id: str = ""
    title: str = ""
    body: str = ""
    author_name: str = ""
    author_handle: str = ""
    created_at_source: str = ""
    scraped_at: str = Field(default_factory=utcnow_iso)
    business_name: str = ""
    website: str = ""
    phone: str = ""
    email: str = ""
    location_city: str = ""
    location_state: str = ""
    location_country: str = ""
    incident_type: IncidentType | str = IncidentType.OTHER
    incident_subtype: str = ""
    urgency_level: UrgencyLevel | str = UrgencyLevel.MEDIUM
    owner_intent: OwnerIntent | str = OwnerIntent.UNCLEAR
    lead_score: int = 0
    ai_summary: str = ""
    evidence_snippets: list[str] = Field(default_factory=list)
    sentiment: str = "neutral"
    buying_signal: str = ""
    confidence_score: float = 0.0
    duplicate_flag: bool = False
    keyword_matched: str = ""

    @property
    def priority_band(self) -> str:
        return priority_band_from_score(self.lead_score)

    def export_row(self) -> dict[str, Any]:
        return {
            "Priority Band": self.priority_band,
            "Lead Score": self.lead_score,
            "Source": self.source,
            "Keyword Matched": self.keyword_matched,
            "Incident Type": self.incident_type,
            "Urgency": self.urgency_level,
            "Owner Intent": self.owner_intent,
            "Business Name": self.business_name,
            "Website": self.website,
            "Phone": self.phone,
            "Email": self.email,
            "City": self.location_city,
            "State": self.location_state,
            "Country": self.location_country,
            "Title": self.title,
            "Body": self.body,
            "AI Summary": self.ai_summary,
            "Evidence Snippets": " | ".join(self.evidence_snippets),
            "Source URL": self.source_url,
            "Author Name": self.author_name,
            "Author Handle": self.author_handle,
            "Created At Source": self.created_at_source,
            "Scraped At": self.scraped_at,
            "Confidence Score": self.confidence_score,
            "Duplicate Flag": self.duplicate_flag,
        }


class JobMetadata(BaseModel):
    model_config = ConfigDict(extra="ignore")

    run_timestamp: str = Field(default_factory=utcnow_iso)
    sources: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    limit: int = 0
    min_score: int = 0
    output: str = ""
    total_records_scraped: int = 0
    duplicate_records: int = 0
    total_exported: int = 0
    qualified_count: int = 0
    priority_count: int = 0
    counts_by_source: dict[str, int] = Field(default_factory=dict)
    counts_by_incident_type: dict[str, int] = Field(default_factory=dict)
    browser_report: dict[str, Any] = Field(default_factory=dict)
