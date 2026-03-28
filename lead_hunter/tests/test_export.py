"""Tests for Excel export."""

from pathlib import Path

from openpyxl import load_workbook

from lead_hunter.exporters.excel_exporter import ExcelExporter
from lead_hunter.models import JobMetadata, LeadRecord



def test_excel_export_creates_required_sheets() -> None:
    export_dir = Path("exports")
    export_dir.mkdir(exist_ok=True)
    output = export_dir / "test_clients.xlsx"
    try:
        leads = [
            LeadRecord(
                source="reddit",
                source_url="https://reddit.com/r/test/comments/abc123/post",
                title="Suspended listing",
                body="My business was suspended.",
                lead_score=82,
            )
        ]
        metadata = JobMetadata(
            sources=["reddit"],
            keywords=["google business profile suspended"],
            limit=1,
            min_score=40,
            output=str(output),
            total_records_scraped=1,
            total_exported=1,
            qualified_count=1,
            priority_count=1,
            counts_by_source={"reddit": 1},
            counts_by_incident_type={"profile_suspended": 1},
        )

        ExcelExporter().export(leads, metadata, str(output), with_summary=True)

        workbook = load_workbook(output)
        assert workbook.sheetnames == ["Leads", "Summary", "Job Metadata"]
        assert workbook["Leads"]["A2"].value == "priority"
    finally:
        if output.exists():
            output.unlink()
