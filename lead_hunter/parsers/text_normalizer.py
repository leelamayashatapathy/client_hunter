"""Text normalization helpers."""

from __future__ import annotations

import re

WHITESPACE_RE = re.compile(r"\s+")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
NON_WORD_RE = re.compile(r"[^a-z0-9\s]")



def compact_whitespace(value: str) -> str:
    return WHITESPACE_RE.sub(" ", value or "").strip()



def normalize_text(value: str) -> str:
    return compact_whitespace(value)



def matchable_text(value: str) -> str:
    lowered = (value or "").lower()
    return compact_whitespace(NON_WORD_RE.sub(" ", lowered))



def sentence_chunks(value: str) -> list[str]:
    normalized = compact_whitespace(value)
    if not normalized:
        return []
    return [chunk.strip() for chunk in SENTENCE_SPLIT_RE.split(normalized) if chunk.strip()]
