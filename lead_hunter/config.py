"""Configuration loading and merge logic."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from lead_hunter.constants import DEFAULT_KEYWORDS, DEFAULT_LIMIT, DEFAULT_MIN_SCORE, DEFAULT_SOURCES


class LightpandaSettings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mode: str = Field(default_factory=lambda: os.getenv("LIGHTPANDA_MODE", "local"))
    host: str = Field(default_factory=lambda: os.getenv("LIGHTPANDA_HOST", "127.0.0.1"))
    port: int = Field(default_factory=lambda: int(os.getenv("LIGHTPANDA_PORT", "9222")))
    ws: str = Field(default_factory=lambda: os.getenv("LIGHTPANDA_WS", ""))
    token: str = Field(default_factory=lambda: os.getenv("LIGHTPANDA_TOKEN", ""))
    binary: str = Field(default_factory=lambda: os.getenv("LIGHTPANDA_BIN", "lightpanda"))
    startup_timeout_sec: int = Field(default_factory=lambda: int(os.getenv("LIGHTPANDA_STARTUP_TIMEOUT", "20")))


class RunConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sources: list[str] = Field(default_factory=lambda: DEFAULT_SOURCES.copy())
    keywords: list[str] = Field(default_factory=lambda: DEFAULT_KEYWORDS.copy())
    limit: int = DEFAULT_LIMIT
    min_score: int = DEFAULT_MIN_SCORE
    output: str = "./exports/clients.xlsx"
    with_summary: bool = True
    browser: LightpandaSettings = Field(default_factory=LightpandaSettings)

    @field_validator("sources", "keywords", mode="before")
    @classmethod
    def _split_csv(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return [str(item).strip() for item in value if str(item).strip()]

    @field_validator("sources")
    @classmethod
    def _validate_sources(cls, value: list[str]) -> list[str]:
        invalid = sorted(set(value) - set(DEFAULT_SOURCES))
        if invalid:
            raise ValueError(f"Unsupported sources: {', '.join(invalid)}")
        return value



def load_config_file(path: str | Path) -> RunConfig:
    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    return RunConfig.model_validate(raw)



def build_run_config(
    config_path: str | None = None,
    *,
    sources: str | list[str] | None = None,
    keywords: str | list[str] | None = None,
    limit: int | None = None,
    output: str | None = None,
    min_score: int | None = None,
    with_summary: bool | None = None,
) -> RunConfig:
    base = load_config_file(config_path) if config_path else RunConfig()
    updates: dict[str, Any] = {}
    if sources:
        updates["sources"] = sources
    if keywords:
        updates["keywords"] = keywords
    if limit is not None:
        updates["limit"] = limit
    if output:
        updates["output"] = output
    if min_score is not None:
        updates["min_score"] = min_score
    if with_summary is not None:
        updates["with_summary"] = with_summary
    if not updates:
        return base
    merged = base.model_dump()
    merged.update(updates)
    return RunConfig.model_validate(merged)



def ensure_output_parent(output: str) -> Path:
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_path
