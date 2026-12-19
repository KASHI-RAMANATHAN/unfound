"""Tests for structured JSON and JSONL export."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from intelligence_engine.export.json_export import export_bundles_json, export_bundles_jsonl
from intelligence_engine.schemas import BrandBundleExport, BrandRead, BrandStatus, CrawlStatus


def test_json_and_jsonl_export(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    bundle = BrandBundleExport(
        brand=BrandRead(
            id="b-1",
            name="Zari & Clay",
            slug="zari-clay",
            official_website="https://zariandclay.example.in/",
            canonical_domain="zariandclay.example.in",
            discovery_source="seed",
            discovered_at=now,
            research_status=CrawlStatus.SUCCESS,
            editorial_status=BrandStatus.APPROVED,
            is_synthetic_test=True,
        )
    )

    json_path = export_bundles_json([bundle], tmp_path / "out.json")
    jsonl_path = export_bundles_jsonl([bundle], tmp_path / "out.jsonl")

    loaded_json = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(loaded_json) == 1
    assert loaded_json[0]["brand"]["slug"] == "zari-clay"

    lines = [line for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["brand"]["editorial_status"] == "APPROVED"
