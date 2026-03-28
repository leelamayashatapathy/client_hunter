"""Lead scoring service."""

from __future__ import annotations

from lead_hunter.constants import NEGATIVE_SCORE_RULES, POSITIVE_SCORE_RULES
from lead_hunter.models import LeadRecord
from lead_hunter.parsers.text_normalizer import matchable_text


class LeadScorer:
    def score(self, lead: LeadRecord) -> LeadRecord:
        text = matchable_text(f"{lead.title} {lead.body}")
        score = 10 if lead.incident_type != "other" else 0
        evidence: list[str] = []

        for phrase, points in POSITIVE_SCORE_RULES.items():
            if phrase in text:
                score += points
                evidence.append(phrase)

        if lead.website:
            score += 8
            evidence.append("includes website")
        if lead.business_name:
            score += 8
            evidence.append("includes business name")
        if any([lead.location_city, lead.location_state, lead.location_country]):
            score += 6
            evidence.append("includes location")
        if "?" in lead.body or "please help" in text or "need help" in text:
            score += 8
            evidence.append("asks for help")
        if lead.owner_intent == "consumer_only":
            score -= 15
            evidence.append("consumer only")
        if lead.owner_intent == "research_only":
            score -= 12
            evidence.append("research only")

        for phrase, points in NEGATIVE_SCORE_RULES.items():
            if phrase in text:
                score += points
                evidence.append(phrase)

        if "resolved" in text or "fixed now" in text:
            score -= 12
        if not any(token in text for token in ("my business", "our business", "my listing", "our listing")) and lead.business_name == "":
            score -= 6

        score = max(0, min(100, score))
        confidence = min(0.99, round(0.35 + (len(evidence) * 0.05) + (score / 200), 2))
        buying_signal = self._buying_signal(score)

        return lead.model_copy(
            update={
                "lead_score": score,
                "evidence_snippets": evidence[:6],
                "buying_signal": buying_signal,
                "confidence_score": confidence,
            }
        )

    def _buying_signal(self, score: int) -> str:
        if score >= 80:
            return "urgent owner pain"
        if score >= 60:
            return "qualified outreach"
        if score >= 40:
            return "monitor for follow-up"
        return "ignore"
