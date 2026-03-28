"""Lead enrichment service."""

from __future__ import annotations

from lead_hunter.models import LeadRecord
from lead_hunter.parsers.entity_extractor import extract_entities
from lead_hunter.parsers.text_normalizer import sentence_chunks

NEGATIVE_SENTIMENT_MARKERS = ("scam", "suspended", "hijack", "fake", "lost", "frustrat", "extortion")
POSITIVE_SENTIMENT_MARKERS = ("resolved", "fixed", "thank you")


class LeadEnrichmentService:
    def enrich(self, lead: LeadRecord) -> LeadRecord:
        text = f"{lead.title}. {lead.body}"
        entities = extract_entities(text, lead.source_url)
        evidence = self._evidence_sentences(text, lead.keyword_matched)
        sentiment = self._sentiment(text)
        ai_summary = self._summary(lead)

        return lead.model_copy(
            update={
                "business_name": lead.business_name or entities["business_name"],
                "website": lead.website or entities["website"],
                "phone": lead.phone or entities["phone"],
                "email": lead.email or entities["email"],
                "location_city": lead.location_city or entities["location_city"],
                "location_state": lead.location_state or entities["location_state"],
                "location_country": lead.location_country or entities["location_country"],
                "ai_summary": ai_summary,
                "evidence_snippets": evidence or lead.evidence_snippets,
                "sentiment": sentiment,
            }
        )

    def _evidence_sentences(self, text: str, keyword: str) -> list[str]:
        chunks = sentence_chunks(text)
        if not chunks:
            return []
        if keyword:
            matched = [chunk for chunk in chunks if any(part.strip().lower() in chunk.lower() for part in keyword.split(",") if part.strip())]
            if matched:
                return matched[:3]
        return chunks[:3]

    def _sentiment(self, text: str) -> str:
        lowered = text.lower()
        if any(marker in lowered for marker in NEGATIVE_SENTIMENT_MARKERS):
            return "negative"
        if any(marker in lowered for marker in POSITIVE_SENTIMENT_MARKERS):
            return "positive"
        return "neutral"

    def _summary(self, lead: LeadRecord) -> str:
        incident = str(lead.incident_type).replace("_", " ") if lead.incident_type else "issue"
        urgency = str(lead.urgency_level)
        source = lead.source
        subject = lead.business_name or "Business owner"
        return f"{subject} reported a {incident} case on {source} with {urgency} urgency."
