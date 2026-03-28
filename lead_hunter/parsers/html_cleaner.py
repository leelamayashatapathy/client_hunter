"""Helpers for stripping HTML into readable text."""

from __future__ import annotations

import html
import re

SCRIPT_RE = re.compile(r"<(script|style)[^>]*>.*?</\\1>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")



def clean_html(value: str) -> str:
    if not value:
        return ""
    text = SCRIPT_RE.sub(" ", value)
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text)
    return WHITESPACE_RE.sub(" ", text).strip()
