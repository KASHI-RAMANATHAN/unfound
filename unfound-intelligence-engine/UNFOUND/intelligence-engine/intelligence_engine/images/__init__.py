"""Image and visual asset discovery with strict permission tracking."""

from intelligence_engine.images.image_discovery import discover_images_from_page
from intelligence_engine.images.permissions import (
    PermissionAssessment,
    assess_image_permission,
    verify_image_accessibility,
)

__all__ = [
    "PermissionAssessment",
    "assess_image_permission",
    "discover_images_from_page",
    "verify_image_accessibility",
]
