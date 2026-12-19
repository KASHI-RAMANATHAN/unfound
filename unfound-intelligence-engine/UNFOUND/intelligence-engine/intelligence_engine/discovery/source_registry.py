"""Configurable source registry backed by JSON seed file and SQLAlchemy storage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from intelligence_engine.schemas import CrawlStatus, DiscoveryMethod, SourceCreate, SourceRead, SourceType
from intelligence_engine.storage.repositories import SourceRepository


class SourceRegistry:
    """Loads, persists, enables, disables, and queries discovery sources."""

    def __init__(self, repo: SourceRepository) -> None:
        self.repo = repo

    def load_from_file(self, path: Path) -> list[SourceRead]:
        if not path.exists():
            return []
        raw = json.loads(path.read_text(encoding="utf-8"))
        entries = raw.get("sources", []) if isinstance(raw, dict) else raw
        saved: list[SourceRead] = []
        for item in entries:
            source = SourceCreate(
                name=item["name"],
                url=item["url"],
                source_type=SourceType(item.get("source_type", "curated_seed")),
                discovery_method=DiscoveryMethod(item.get("discovery_method", "curated_json")),
                permission_notes=item.get("permission_notes", "Publicly accessible source"),
                enabled=bool(item.get("enabled", True)),
                seed_brands=list(item.get("seed_brands", [])),
            )
            saved.append(self.repo.upsert_source(source))
        return saved

    def add_source(self, source: SourceCreate) -> SourceRead:
        return self.repo.upsert_source(source)

    def list_sources(self, enabled_only: bool = False) -> list[SourceRead]:
        rows = self.repo.list_sources(enabled_only=enabled_only)
        return [SourceRead.model_validate(row) for row in rows]

    def set_enabled(self, source_id: str, enabled: bool) -> Optional[SourceRead]:
        return self.repo.set_enabled(source_id, enabled)

    def mark_checked(self, source_id: str, status: CrawlStatus) -> None:
        self.repo.mark_checked(source_id, status)
