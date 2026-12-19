"""Evidence provenance builder separating extracted facts from interpretations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from intelligence_engine.schemas import EvidenceCreate, VerificationStatus


def make_evidence(
    *,
    entity_type: str,
    entity_id: str,
    field_name: str,
    value: Any,
    source_url: str,
    extraction_method: str,
    confidence: float = 0.75,
    verification_status: VerificationStatus = VerificationStatus.EXTRACTED,
    extracted_at: Optional[datetime] = None,
) -> EvidenceCreate:
    """Construct a structured EvidenceCreate record with full provenance."""
    if isinstance(value, (dict, list)):
        text_value = str(value)[:1000]
    else:
        text_value = str(value).strip()[:1000]

    return EvidenceCreate(
        entity_type=entity_type,
        entity_id=entity_id,
        field_name=field_name,
        extracted_value=text_value,
        source_url=source_url,
        extraction_method=extraction_method,
        extracted_at=extracted_at or datetime.now(timezone.utc),
        confidence=max(0.0, min(1.0, confidence)),
        verification_status=verification_status,
    )


def build_brand_evidence(
    *,
    brand_id: str,
    extracted_fields: dict[str, Any],
    field_sources: dict[str, tuple[str, str, float]],
) -> list[EvidenceCreate]:
    """Convert extracted brand fields and per-field provenance into EvidenceCreate items."""
    records: list[EvidenceCreate] = []
    for field_name, value in extracted_fields.items():
        if not value:
            continue
        source_url, method, confidence = field_sources.get(
            field_name, ("unknown", "html_extraction", 0.65)
        )
        records.append(
            make_evidence(
                entity_type="brand",
                entity_id=brand_id,
                field_name=field_name,
                value=value,
                source_url=source_url,
                extraction_method=method,
                confidence=confidence,
            )
        )
    return records
