"""Typer CLI for lead_hunter."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from lead_hunter.config import build_run_config
from lead_hunter.constants import DEFAULT_KEYWORDS
from lead_hunter.exporters.excel_exporter import ExcelExporter
from lead_hunter.logging_config import configure_logging
from lead_hunter.models import JobMetadata
from lead_hunter.services.classifier import LeadClassifier
from lead_hunter.services.dedupe import LeadDeduper
from lead_hunter.services.enrichment import LeadEnrichmentService
from lead_hunter.services.normalizer import LeadNormalizer
from lead_hunter.services.runner import LeadHunterRunner
from lead_hunter.services.scoring import LeadScorer
from lead_hunter.browser.browser_manager import BrowserManager

app = typer.Typer(help="Local-first lead hunting CLI")
keywords_app = typer.Typer(help="Keyword helpers")
app.add_typer(keywords_app, name="keywords")

logger = configure_logging()


@app.command("run")
def run_command(
    sources: str | None = typer.Option(None, "--sources", help="Comma-separated sources"),
    keywords: str | None = typer.Option(None, "--keywords", help="Comma-separated keywords"),
    config: str | None = typer.Option(None, "--config", help="Path to YAML config"),
    limit: int | None = typer.Option(None, "--limit", help="Total record limit"),
    output: str | None = typer.Option(None, "--output", help="Excel output path"),
    min_score: int | None = typer.Option(None, "--min-score", help="Minimum score to export"),
    with_summary: bool = typer.Option(True, "--with-summary/--no-summary", help="Write Summary and Job Metadata sheets"),
) -> None:
    run_config = build_run_config(
        config,
        sources=sources,
        keywords=keywords,
        limit=limit,
        output=output,
        min_score=min_score,
        with_summary=with_summary,
    )
    runner = LeadHunterRunner(run_config, logger)
    leads, metadata = runner.run()
    path = ExcelExporter().export(leads, metadata, run_config.output, with_summary=run_config.with_summary)
    typer.echo(f"exported={len(leads)} output={path}")


@keywords_app.command("seed")
def keywords_seed() -> None:
    typer.echo("\n".join(DEFAULT_KEYWORDS))


@app.command("test-browsers")
def test_browsers() -> None:
    run_config = build_run_config()
    with BrowserManager(run_config.browser, logger) as browser_manager:
        typer.echo(json.dumps(browser_manager.test_runtimes(), indent=2))


@app.command("sample-export")
def sample_export(
    output: str = typer.Option("./exports/sample_clients.xlsx", "--output", help="Excel output path"),
    with_summary: bool = typer.Option(True, "--with-summary/--no-summary", help="Write Summary and Job Metadata sheets"),
) -> None:
    fixture_path = Path(__file__).parent / "fixtures" / "sample_posts.json"
    payloads = json.loads(fixture_path.read_text(encoding="utf-8"))

    normalizer = LeadNormalizer()
    classifier = LeadClassifier()
    enrichment = LeadEnrichmentService()
    scorer = LeadScorer()
    deduper = LeadDeduper()

    leads = []
    for payload in payloads:
        lead = normalizer.normalize(payload)
        lead = classifier.classify(lead)
        lead = enrichment.enrich(lead)
        lead = scorer.score(lead)
        leads.append(lead)

    unique_leads, duplicate_count = deduper.dedupe(leads)
    metadata = JobMetadata(
        sources=sorted({lead.source for lead in unique_leads}),
        keywords=[payload.get("keyword", "") for payload in payloads],
        limit=len(payloads),
        min_score=0,
        output=output,
        total_records_scraped=len(payloads),
        duplicate_records=duplicate_count,
        total_exported=len(unique_leads),
        qualified_count=sum(1 for lead in unique_leads if lead.lead_score >= 60),
        priority_count=sum(1 for lead in unique_leads if lead.lead_score >= 80),
        counts_by_source={lead.source: sum(1 for item in unique_leads if item.source == lead.source) for lead in unique_leads},
        counts_by_incident_type={
            str(lead.incident_type): sum(1 for item in unique_leads if item.incident_type == lead.incident_type)
            for lead in unique_leads
        },
        browser_report={},
    )
    path = ExcelExporter().export(unique_leads, metadata, output, with_summary=with_summary)
    typer.echo(f"exported={len(unique_leads)} output={path}")
