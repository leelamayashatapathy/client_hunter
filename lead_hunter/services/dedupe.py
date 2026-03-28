"""Lead deduplication service."""

from __future__ import annotations

from rapidfuzz import fuzz

from lead_hunter.models import LeadRecord
from lead_hunter.parsers.text_normalizer import matchable_text
from lead_hunter.parsers.url_helpers import clean_url


class LeadDeduper:
    def dedupe(self, leads: list[LeadRecord], similarity_threshold: int = 88) -> tuple[list[LeadRecord], int]:
        unique: list[LeadRecord] = []
        seen_urls: set[str] = set()
        seen_external_ids: set[tuple[str, str]] = set()
        duplicate_count = 0

        for lead in sorted(leads, key=lambda item: item.lead_score, reverse=True):
            source_url = clean_url(lead.source_url)
            external_key = (lead.source, lead.external_post_id)
            if source_url and source_url in seen_urls:
                duplicate_count += 1
                continue
            if lead.external_post_id and external_key in seen_external_ids:
                duplicate_count += 1
                continue
            if self._is_fuzzy_duplicate(lead, unique, similarity_threshold):
                duplicate_count += 1
                continue

            seen_urls.add(source_url)
            if lead.external_post_id:
                seen_external_ids.add(external_key)
            unique.append(lead.model_copy(update={"duplicate_flag": False}))

        return unique, duplicate_count

    def _is_fuzzy_duplicate(self, lead: LeadRecord, unique: list[LeadRecord], threshold: int) -> bool:
        haystack = matchable_text(f"{lead.title} {lead.body}")
        for existing in unique:
            needle = matchable_text(f"{existing.title} {existing.body}")
            if fuzz.token_set_ratio(haystack, needle) >= threshold:
                return True
        return False
