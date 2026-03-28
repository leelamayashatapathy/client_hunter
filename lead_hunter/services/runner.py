"""Pipeline runner."""

from __future__ import annotations

import logging
from collections import Counter

from lead_hunter.adapters.google_business_community import GoogleBusinessCommunityAdapter
from lead_hunter.adapters.reddit import RedditAdapter
from lead_hunter.adapters.x_twitter import XTwitterAdapter
from lead_hunter.browser.browser_manager import BrowserManager
from lead_hunter.config import RunConfig
from lead_hunter.models import JobMetadata, LeadRecord
from lead_hunter.services.classifier import LeadClassifier
from lead_hunter.services.dedupe import LeadDeduper
from lead_hunter.services.enrichment import LeadEnrichmentService
from lead_hunter.services.normalizer import LeadNormalizer
from lead_hunter.services.scoring import LeadScorer

ADAPTERS = {
    "reddit": RedditAdapter,
    "x": XTwitterAdapter,
    "google_community": GoogleBusinessCommunityAdapter,
}


class LeadHunterRunner:
    def __init__(self, config: RunConfig, logger: logging.Logger | None = None) -> None:
        self.config = config
        self.logger = logger or logging.getLogger(__name__)
        self.normalizer = LeadNormalizer()
        self.classifier = LeadClassifier()
        self.enrichment = LeadEnrichmentService()
        self.scorer = LeadScorer()
        self.deduper = LeadDeduper()

    def run(self) -> tuple[list[LeadRecord], JobMetadata]:
        total_records_scraped = 0
        raw_leads: list[dict[str, object]] = []
        query_count = max(1, len(self.config.sources) * len(self.config.keywords))
        per_query_limit = max(1, -(-self.config.limit // query_count))

        with BrowserManager(self.config.browser, self.logger) as browser_manager:
            browser_report = browser_manager.test_runtimes()
            for source in self.config.sources:
                adapter_cls = ADAPTERS[source]
                adapter = adapter_cls(browser_manager, self.logger)
                for keyword in self.config.keywords:
                    remaining = self.config.limit - total_records_scraped
                    if remaining <= 0:
                        break
                    query_limit = min(per_query_limit, remaining)
                    self.logger.info("Running source=%s keyword=%s limit=%s", source, keyword, query_limit)
                    records = adapter.run(keyword, query_limit)
                    total_records_scraped += len(records)
                    raw_leads.extend(records)

        normalized = self.normalizer.normalize_many(raw_leads)
        processed: list[LeadRecord] = []
        for lead in normalized:
            classified = self.classifier.classify(lead)
            enriched = self.enrichment.enrich(classified)
            rescored = self.scorer.score(enriched)
            processed.append(rescored)

        filtered = [lead for lead in processed if lead.lead_score >= self.config.min_score]
        deduped, duplicate_count = self.deduper.dedupe(filtered)
        deduped = sorted(deduped, key=lambda item: item.lead_score, reverse=True)[: self.config.limit]

        metadata = JobMetadata(
            sources=self.config.sources,
            keywords=self.config.keywords,
            limit=self.config.limit,
            min_score=self.config.min_score,
            output=self.config.output,
            total_records_scraped=total_records_scraped,
            duplicate_records=duplicate_count,
            total_exported=len(deduped),
            qualified_count=sum(1 for lead in deduped if lead.lead_score >= 60),
            priority_count=sum(1 for lead in deduped if lead.lead_score >= 80),
            counts_by_source=dict(Counter(lead.source for lead in deduped)),
            counts_by_incident_type=dict(Counter(str(lead.incident_type) for lead in deduped)),
            browser_report=browser_report,
        )
        return deduped, metadata
