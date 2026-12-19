"""Shared external URL validation.

Only HTTP and HTTPS links are accepted for public and admin URLs. The same
helper is used when data is written and when catalogue responses are rendered,
so malformed or unsafe schemes such as ``javascript:`` never reach the client.
"""
from __future__ import annotations

from typing import Any, Optional
from urllib.parse import urlsplit

from app.core.errors import AppError

MAX_EXTERNAL_URL_LENGTH = 2048
_ALLOWED_SCHEMES = {"http", "https"}


class InvalidURLError(AppError):
    def __init__(self, message: str, *, field: str = "url"):
        super().__init__(message, code="invalid_url", status_code=422, details={"field": field})


def is_safe_external_url(value: Any) -> bool:
    """True when *value* is an absolute HTTP(S) URL with a hostname."""
    if not isinstance(value, str):
        return False
    raw = value.strip()
    if not raw or len(raw) > MAX_EXTERNAL_URL_LENGTH:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in raw):
        return False
    try:
        parsed = urlsplit(raw)
        if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
            return False
        if not parsed.hostname:
            return False
        # Credentials in a public link are never legitimate here.
        if parsed.username or parsed.password:
            return False
        _ = parsed.port  # raises ValueError for malformed ports
    except ValueError:
        return False
    return True


def validate_external_url(value: Optional[str], *, field: str = "url", allow_blank: bool = True) -> Optional[str]:
    """Return the stripped URL or raise 422 when it is not HTTP(S)."""
    if value is None or str(value).strip() == "":
        if allow_blank:
            return None
        raise InvalidURLError(f"{field} is required and must be an http or https URL", field=field)
    cleaned = str(value).strip()
    if not is_safe_external_url(cleaned):
        raise InvalidURLError(f"{field} must be an http or https URL", field=field)
    return cleaned


def safe_external_url_or_none(value: Any) -> Optional[str]:
    """Return the URL when safe, otherwise None. Used for responses and links."""
    if not is_safe_external_url(value):
        return None
    return str(value).strip()


def is_safe_image_reference(value: Any) -> bool:
    """Allow an HTTP(S) URL or a site-local path (such as ``/static/...``)."""
    if not isinstance(value, str) or not value.strip():
        return False
    raw = value.strip()
    if is_safe_external_url(raw):
        return True
    return raw.startswith("/") and not raw.startswith("//") and not any(ch.isspace() for ch in raw)


def safe_image_reference_or_none(value: Any) -> Optional[str]:
    if not is_safe_image_reference(value):
        return None
    return str(value).strip()
