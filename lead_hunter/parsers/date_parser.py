"""Date parsing helpers."""

from __future__ import annotations

from datetime import timezone
import re

from dateutil import parser as date_parser



def parse_date(value: str | None) -> str:
    if not value:
        return ""
    normalized = re.sub(r'\s*[\u00B7\u2022]\s*', ' ', value).strip()
    try:
        parsed = date_parser.parse(normalized)
    except (ValueError, OverflowError, TypeError):
        return ""
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()
