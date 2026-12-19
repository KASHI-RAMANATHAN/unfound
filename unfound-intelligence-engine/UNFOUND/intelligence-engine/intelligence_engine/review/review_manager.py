"""Human-in-the-loop review and quality control workflow."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from intelligence_engine.quality.evidence import make_evidence
from intelligence_engine.quality.validation import ValidationReport, validate_brand_readiness
from intelligence_engine.schemas import (
    BrandRead,
    BrandStatus,
    BrandUpdate,
    EvaluationRead,
    EvidenceRead,
    ImageReferenceRead,
    ProductRead,
    ReviewAction,
    ReviewCreate,
    ReviewRead,
    VerificationStatus,
)
from intelligence_engine.storage.repositories import (
    BrandRepository,
    EvaluationRepository,
    EvidenceRepository,
    ImageRepository,
    ProductRepository,
    ReviewRepository,
)


@dataclass
class BrandReviewDossier:
    brand: BrandRead
    products: list[ProductRead]
    images: list[ImageReferenceRead]
    evidence: list[EvidenceRead]
    latest_evaluation: Optional[EvaluationRead]
    reviews: list[ReviewRead]
    validation: ValidationReport


class ReviewManager:
    """Manages inspection, field correction, approval, rejection, and re-research queuing."""

    def __init__(
        self,
        brand_repo: BrandRepository,
        product_repo: ProductRepository,
        image_repo: ImageRepository,
        evidence_repo: EvidenceRepository,
        evaluation_repo: EvaluationRepository,
        review_repo: ReviewRepository,
    ) -> None:
        self.brand_repo = brand_repo
        self.product_repo = product_repo
        self.image_repo = image_repo
        self.evidence_repo = evidence_repo
        self.evaluation_repo = evaluation_repo
        self.review_repo = review_repo

    def list_queue(
        self,
        status: Optional[BrandStatus] = None,
        limit: int = 50,
    ) -> list[BrandRead]:
        return self.brand_repo.list_brands(status=status, limit=limit)

    def get_dossier(self, brand_id: str) -> Optional[BrandReviewDossier]:
        row = self.brand_repo.get_by_id(brand_id)
        if not row:
            return None
        brand = BrandRead.model_validate(row)
        products = self.product_repo.list_by_brand(brand_id)
        images = self.image_repo.list_by_brand(brand_id)
        evidence = self.evidence_repo.list_for_entity("brand", brand_id)
        for p in products:
            evidence.extend(self.evidence_repo.list_for_entity("product", p.id))
        latest_eval = self.evaluation_repo.get_latest_for_brand(brand_id)
        reviews = self.review_repo.list_by_brand(brand_id)
        validation = validate_brand_readiness(brand, len(products), len(images))
        return BrandReviewDossier(
            brand=brand,
            products=products,
            images=images,
            evidence=evidence,
            latest_evaluation=latest_eval,
            reviews=reviews,
            validation=validation,
        )

    def edit_brand_fields(
        self,
        brand_id: str,
        patch: BrandUpdate,
        reviewer: str = "human_editor",
        notes: Optional[str] = None,
    ) -> Optional[BrandRead]:
        existing = self.brand_repo.get_by_id(brand_id)
        if not existing:
            return None

        changes: dict[str, dict[str, object]] = {}
        patch_data = patch.model_dump(exclude_none=True)
        for field, new_val in patch_data.items():
            old_val = getattr(existing, field, None)
            if old_val != new_val:
                changes[field] = {"old": old_val, "new": new_val}

        updated = self.brand_repo.update_fields(brand_id, patch)
        if not updated:
            return None

        for field, diff in changes.items():
            self.evidence_repo.add_evidence(
                make_evidence(
                    entity_type="brand",
                    entity_id=brand_id,
                    field_name=field,
                    value=diff["new"],
                    source_url=updated.official_website,
                    extraction_method=f"human_edit:{reviewer}",
                    confidence=1.0,
                    verification_status=VerificationStatus.HUMAN_VERIFIED,
                )
            )

        self.review_repo.record_review(
            ReviewCreate(
                brand_id=brand_id,
                action=ReviewAction.EDIT,
                reviewer=reviewer,
                notes=notes or "Edited extracted brand fields",
                changes=changes,
            ),
            resulting_status=updated.editorial_status,
        )
        return updated

    def decide(
        self,
        brand_id: str,
        action: ReviewAction,
        reviewer: str = "human_editor",
        notes: Optional[str] = None,
    ) -> Optional[BrandRead]:
        status_map = {
            ReviewAction.APPROVE: BrandStatus.APPROVED,
            ReviewAction.REJECT: BrandStatus.REJECTED,
            ReviewAction.NEEDS_REVIEW: BrandStatus.NEEDS_REVIEW,
            ReviewAction.REQUEUE_RESEARCH: BrandStatus.RESEARCHABLE_AGAIN,
        }
        if action not in status_map:
            raise ValueError(f"Unsupported decision action: {action}")

        target_status = status_map[action]
        updated = self.brand_repo.set_status(brand_id, target_status)
        if not updated:
            return None

        self.review_repo.record_review(
            ReviewCreate(
                brand_id=brand_id,
                action=action,
                reviewer=reviewer,
                notes=notes,
                changes={"editorial_status": target_status.value},
            ),
            resulting_status=target_status,
        )
        return updated
