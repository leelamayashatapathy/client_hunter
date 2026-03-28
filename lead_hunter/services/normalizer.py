"""Lead normalization service."""

from __future__ import annotations

from lead_hunter.models import LeadRecord, utcnow_iso
from lead_hunter.parsers.date_parser import parse_date
from lead_hunter.parsers.entity_extractor import extract_entities
from lead_hunter.parsers.text_normalizer import compact_whitespace
from lead_hunter.parsers.url_helpers import clean_url, extract_post_id


class LeadNormalizer:
    def normalize(self, payload: dict[str, object]) -> LeadRecord:
        title = compact_whitespace(str(payload.get("title", "")))
        body = compact_whitespace(str(payload.get("body", "")))
        source_url = clean_url(str(payload.get("source_url", "") or payload.get("url", "")))
        entities = extract_entities(f"{title}. {body}", source_url)

        return LeadRecord(
            source=compact_whitespace(str(payload.get("source", ""))),
            source_url=source_url,
            external_post_id=compact_whitespace(str(payload.get("external_post_id", "") or extract_post_id(source_url))),
            title=title,
            body=body,
            author_name=compact_whitespace(str(payload.get("author_name", ""))),
            author_handle=compact_whitespace(str(payload.get("author_handle", ""))),
            created_at_source=parse_date(str(payload.get("created_at_source", ""))),
            scraped_at=compact_whitespace(str(payload.get("scraped_at", ""))) or utcnow_iso(),
            business_name=compact_whitespace(str(payload.get("business_name", "") or entities["business_name"])),
            website=compact_whitespace(str(payload.get("website", "") or entities["website"])),
            phone=compact_whitespace(str(payload.get("phone", "") or entities["phone"])),
            email=compact_whitespace(str(payload.get("email", "") or entities["email"])),
            location_city=compact_whitespace(str(payload.get("location_city", "") or entities["location_city"])),
            location_state=compact_whitespace(str(payload.get("location_state", "") or entities["location_state"])),
            location_country=compact_whitespace(str(payload.get("location_country", "") or entities["location_country"])),
            keyword_matched=compact_whitespace(str(payload.get("keyword_matched", "") or payload.get("keyword", ""))),
        )

    def normalize_many(self, payloads: list[dict[str, object]]) -> list[LeadRecord]:
        return [self.normalize(payload) for payload in payloads if payload.get("source_url") or payload.get("url")]
