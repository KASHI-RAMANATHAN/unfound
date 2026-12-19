"""Structured JSON and JSONL exporters for validated brand bundles."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from intelligence_engine.schemas import BrandBundleExport


def export_bundles_json(bundles: Iterable[BrandBundleExport], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [bundle.model_dump(mode="json") for bundle in bundles]
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path


def export_bundles_jsonl(bundles: Iterable[BrandBundleExport], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(bundle.model_dump(mode="json"), ensure_ascii=False) for bundle in bundles]
    content = "\n".join(lines) + ("\n" if lines else "")
    output_path.write_text(content, encoding="utf-8")
    return output_path
