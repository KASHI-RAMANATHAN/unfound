import enum

class PublicationStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING = "pending"
    PUBLISHED = "published"
    REJECTED = "rejected"
    NEEDS_RECHECK = "needs_recheck"
    ARCHIVED = "archived"

class CheckStatus(str, enum.Enum):
    UNCHECKED = "unchecked"
    PENDING = "pending"
    PASSED = "passed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"

class UserRole(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"
    MODERATOR = "moderator"

class CollectionVisibility(str, enum.Enum):
    PUBLIC = "public"
    PRIVATE = "private"

class SubmissionStatus(str, enum.Enum):
    RECEIVED = "received"
    UNDER_REVIEW = "under_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"

class AvailabilityStatus(str, enum.Enum):
    UNKNOWN = "unknown"
    IN_STOCK = "in_stock"
    LIMITED = "limited"
    OUT_OF_STOCK = "out_of_stock"
    DISCONTINUED = "discontinued"

class ImagePermissionStatus(str, enum.Enum):
    UNKNOWN = "unknown"
    ALLOWED = "allowed"
    RESTRICTED = "restricted"
    DENIED = "denied"
    ATTRIBUTION_REQUIRED = "attribution_required"
    # Copied from the brand's own published product/brand page and shown with source
    # tracking. This is NOT a reuse grant; rights stay unresolved (see evidence rows
    # with evidence_type='image_rights').
    SOURCE_DISPLAY = "source_display"

class IngestionStage(str, enum.Enum):
    DISCOVERY = "discovery"
    NORMALISE = "normalise"
    DEDUPE = "dedupe"
    PERMISSION = "permission"
    EXTRACT = "extract"
    VALIDATE = "validate"
    EVIDENCE = "evidence"
    SCORE = "score"
    MODERATION = "moderation"
    PUBLISHED = "published"
    REJECTED = "rejected"
    BLOCKED = "blocked"

class AuditAction(str, enum.Enum):
    LOGIN = "login"
    LOGOUT = "logout"
    REGISTER = "register"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    APPROVE = "approve"
    REJECT = "reject"
    DISABLE = "disable"
    ENABLE = "enable"
    SUBMIT = "submit"
    KEEP = "keep"
