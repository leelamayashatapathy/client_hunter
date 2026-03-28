"""Tests for normalization."""

from lead_hunter.services.normalizer import LeadNormalizer



def test_normalization_extracts_entities() -> None:
    payload = {
        "source": "google_community",
        "source_url": "https://support.google.com/business/thread/1234567",
        "title": "Ownership conflict on my listing",
        "body": "Our business Green Leaf Dental in Seattle, WA has a verification issue. Website is greenleafdental.com and email is help@greenleafdental.com.",
        "keyword": "ownership conflict",
    }

    lead = LeadNormalizer().normalize(payload)

    assert lead.business_name == "Green Leaf Dental in Seattle"
    assert lead.website == "https://greenleafdental.com"
    assert lead.email == "help@greenleafdental.com"
    assert lead.location_city == "Seattle"

from lead_hunter.parsers.date_parser import parse_date


def test_parse_date_handles_unicode_middle_dot_separator() -> None:
    assert parse_date('Sep 14, 2025 · 8:51 PM UTC') == '2025-09-14T20:51:00+00:00'
