"""Tests for scoring."""

from lead_hunter.models import LeadRecord
from lead_hunter.services.classifier import LeadClassifier
from lead_hunter.services.scoring import LeadScorer



def test_scoring_priority_lead() -> None:
    lead = LeadRecord(
        source="reddit",
        source_url="https://reddit.com/r/test/comments/abc123/post",
        title="My business listing got suspended after a fake support call",
        body="My business named Apex Collision in Austin, TX was suspended. We lost calls and revenue. Please help fix the ownership issue.",
        business_name="Apex Collision",
        website="https://apexcollision.com",
        location_city="Austin",
        location_state="TX",
    )
    lead = LeadClassifier().classify(lead)
    lead = LeadScorer().score(lead)

    assert lead.lead_score >= 80
    assert lead.buying_signal == "urgent owner pain"



def test_scoring_low_value_discussion() -> None:
    lead = LeadRecord(
        source="x",
        source_url="https://x.com/user/status/123",
        title="SEO discussion for class",
        body="I am a student doing research on local SEO and consumer reviews.",
    )
    lead = LeadClassifier().classify(lead)
    lead = LeadScorer().score(lead)

    assert lead.lead_score < 40
