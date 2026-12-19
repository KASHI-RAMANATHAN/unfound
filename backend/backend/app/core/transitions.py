"""Explicit status enums and permitted transitions for editorial workflows."""
from __future__ import annotations

from app.core.enums import PublicationStatus, SubmissionStatus
from app.core.errors import AppError

PUBLICATION_TRANSITIONS: dict[str, set[str]] = {
    PublicationStatus.DRAFT.value: {
        PublicationStatus.PENDING.value,
        PublicationStatus.PUBLISHED.value,
        PublicationStatus.REJECTED.value,
        PublicationStatus.ARCHIVED.value,
    },
    PublicationStatus.PENDING.value: {
        PublicationStatus.DRAFT.value,
        PublicationStatus.PUBLISHED.value,
        PublicationStatus.REJECTED.value,
        PublicationStatus.ARCHIVED.value,
    },
    PublicationStatus.PUBLISHED.value: {
        PublicationStatus.NEEDS_RECHECK.value,
        PublicationStatus.ARCHIVED.value,
    },
    PublicationStatus.NEEDS_RECHECK.value: {
        PublicationStatus.PUBLISHED.value,
        PublicationStatus.REJECTED.value,
        PublicationStatus.ARCHIVED.value,
    },
    PublicationStatus.REJECTED.value: {
        PublicationStatus.DRAFT.value,
        PublicationStatus.PENDING.value,
        PublicationStatus.ARCHIVED.value,
    },
    PublicationStatus.ARCHIVED.value: {
        PublicationStatus.DRAFT.value,
        PublicationStatus.PENDING.value,
    },
}

SUBMISSION_TRANSITIONS: dict[str, set[str]] = {
    SubmissionStatus.RECEIVED.value: {
        SubmissionStatus.UNDER_REVIEW.value,
        SubmissionStatus.ACCEPTED.value,
        SubmissionStatus.REJECTED.value,
        SubmissionStatus.DUPLICATE.value,
    },
    SubmissionStatus.UNDER_REVIEW.value: {
        SubmissionStatus.ACCEPTED.value,
        SubmissionStatus.REJECTED.value,
        SubmissionStatus.DUPLICATE.value,
    },
    SubmissionStatus.ACCEPTED.value: {SubmissionStatus.REJECTED.value},
    SubmissionStatus.REJECTED.value: {SubmissionStatus.UNDER_REVIEW.value},
    SubmissionStatus.DUPLICATE.value: {SubmissionStatus.UNDER_REVIEW.value},
}


def validate_publication_transition(current: str, target: str) -> str:
    """Validate a publication status change. Same-status calls are no-ops."""
    try:
        target_value = PublicationStatus(target).value
    except ValueError:
        allowed = ", ".join(s.value for s in PublicationStatus)
        raise AppError(f"Invalid publication status. Use one of: {allowed}", code="validation_error", status_code=422)
    if current == target_value:
        return target_value
    allowed_next = PUBLICATION_TRANSITIONS.get(current or PublicationStatus.DRAFT.value, set())
    if target_value not in allowed_next:
        raise AppError(
            f"Cannot change publication status from {current!r} to {target_value!r}",
            code="invalid_transition",
            status_code=422,
        )
    return target_value


def validate_submission_transition(current: str, target: str) -> str:
    try:
        target_value = SubmissionStatus(target).value
    except ValueError:
        allowed = ", ".join(s.value for s in SubmissionStatus)
        raise AppError(f"Invalid submission status. Use one of: {allowed}", code="validation_error", status_code=422)
    if current == target_value:
        return target_value
    allowed_next = SUBMISSION_TRANSITIONS.get(current or SubmissionStatus.RECEIVED.value, set())
    if target_value not in allowed_next:
        raise AppError(
            f"Cannot change submission status from {current!r} to {target_value!r}",
            code="invalid_transition",
            status_code=422,
        )
    return target_value
