"""Lead classification service."""

from __future__ import annotations

from lead_hunter.constants import INCIDENT_PATTERNS, OWNER_INTENT_PATTERNS, URGENCY_PATTERNS
from lead_hunter.models import IncidentType, LeadRecord, OwnerIntent, UrgencyLevel
from lead_hunter.parsers.text_normalizer import matchable_text


class LeadClassifier:
    def classify(self, lead: LeadRecord) -> LeadRecord:
        text = matchable_text(f"{lead.title} {lead.body}")

        incident_type = IncidentType.OTHER.value
        incident_subtype = ""
        for name, phrases in INCIDENT_PATTERNS.items():
            phrase = self._find_phrase(text, phrases)
            if phrase:
                incident_type = name
                incident_subtype = phrase
                break

        owner_intent = OwnerIntent.UNCLEAR.value
        for name, phrases in OWNER_INTENT_PATTERNS.items():
            if self._find_phrase(text, phrases):
                owner_intent = name
                break

        urgency_level = UrgencyLevel.MEDIUM.value
        for name in (UrgencyLevel.CRITICAL.value, UrgencyLevel.HIGH.value, UrgencyLevel.MEDIUM.value, UrgencyLevel.LOW.value):
            phrase = self._find_phrase(text, URGENCY_PATTERNS[name])
            if phrase:
                urgency_level = name
                break

        if incident_type in {IncidentType.PROFILE_SUSPENDED.value, IncidentType.ACCOUNT_COMPROMISE.value} and urgency_level == UrgencyLevel.MEDIUM.value:
            urgency_level = UrgencyLevel.HIGH.value

        return lead.model_copy(
            update={
                "incident_type": incident_type,
                "incident_subtype": incident_subtype,
                "owner_intent": owner_intent,
                "urgency_level": urgency_level,
            }
        )

    def _find_phrase(self, text: str, phrases: tuple[str, ...]) -> str:
        for phrase in phrases:
            if phrase in text:
                return phrase
        return ""
