"""Tests for deduplication."""

from lead_hunter.models import LeadRecord
from lead_hunter.services.dedupe import LeadDeduper



def test_dedupe_by_url_and_similarity() -> None:
    leads = [
        LeadRecord(
            source="reddit",
            source_url="https://reddit.com/r/test/comments/abc123/post",
            external_post_id="abc123",
            title="My business listing got suspended",
            body="My business listing got suspended and I need help immediately.",
            lead_score=75,
        ),
        LeadRecord(
            source="reddit",
            source_url="https://reddit.com/r/test/comments/abc123/post?ref=share",
            external_post_id="abc123",
            title="My business listing got suspended badly",
            body="I need help immediately because my business listing got suspended.",
            lead_score=74,
        ),
    ]

    unique, duplicate_count = LeadDeduper().dedupe(leads)

    assert len(unique) == 1
    assert duplicate_count == 1
