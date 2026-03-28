"""Excel exporter."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font

from lead_hunter.config import ensure_output_parent
from lead_hunter.constants import LEADS_SHEET_COLUMNS
from lead_hunter.models import JobMetadata, LeadRecord


class ExcelExporter:
    def export(self, leads: list[LeadRecord], metadata: JobMetadata, output_path: str, with_summary: bool = True) -> Path:
        destination = ensure_output_parent(output_path)
        leads_rows = [lead.export_row() for lead in leads]
        leads_frame = pd.DataFrame(leads_rows, columns=LEADS_SHEET_COLUMNS)

        with pd.ExcelWriter(destination, engine="openpyxl") as writer:
            leads_frame.to_excel(writer, index=False, sheet_name="Leads")
            if with_summary:
                self._summary_frame(metadata).to_excel(writer, index=False, sheet_name="Summary")
                self._metadata_frame(metadata).to_excel(writer, index=False, sheet_name="Job Metadata")

        self._format_workbook(destination, with_summary)
        return destination

    def _summary_frame(self, metadata: JobMetadata) -> pd.DataFrame:
        rows = [
            {"Metric": "total records scraped", "Value": metadata.total_records_scraped},
            {"Metric": "total exported", "Value": metadata.total_exported},
            {"Metric": "qualified count", "Value": metadata.qualified_count},
            {"Metric": "priority count", "Value": metadata.priority_count},
            {"Metric": "run timestamp", "Value": metadata.run_timestamp},
            {"Metric": "keyword list", "Value": ", ".join(metadata.keywords)},
        ]
        rows.extend({"Metric": f"source::{name}", "Value": count} for name, count in metadata.counts_by_source.items())
        rows.extend({"Metric": f"incident::{name}", "Value": count} for name, count in metadata.counts_by_incident_type.items())
        return pd.DataFrame(rows)

    def _metadata_frame(self, metadata: JobMetadata) -> pd.DataFrame:
        rows = [
            {"Field": "run_timestamp", "Value": metadata.run_timestamp},
            {"Field": "sources", "Value": ", ".join(metadata.sources)},
            {"Field": "keywords", "Value": ", ".join(metadata.keywords)},
            {"Field": "limit", "Value": metadata.limit},
            {"Field": "min_score", "Value": metadata.min_score},
            {"Field": "output", "Value": metadata.output},
            {"Field": "duplicate_records", "Value": metadata.duplicate_records},
            {"Field": "browser_report", "Value": metadata.browser_report},
        ]
        return pd.DataFrame(rows)

    def _format_workbook(self, output_path: Path, with_summary: bool) -> None:
        workbook = load_workbook(output_path)
        sheets = ["Leads"] + (["Summary", "Job Metadata"] if with_summary else [])
        for name in sheets:
            sheet = workbook[name]
            sheet.freeze_panes = "A2"
            for cell in sheet[1]:
                cell.font = Font(bold=True)
            for column_cells in sheet.columns:
                length = max(len(str(cell.value or "")) for cell in column_cells)
                sheet.column_dimensions[column_cells[0].column_letter].width = min(max(length + 2, 14), 60)
        workbook.save(output_path)
