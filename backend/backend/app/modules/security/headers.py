"""Security response headers and a tested Content Security Policy.

The API serves JSON, local catalogue images under ``/static`` and (in
non-production only) Swagger docs. The strict policy blocks scripts and frames
for every production response; the development documentation routes get the
extra CDN/style allowances Swagger UI needs.
"""
from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import get_settings

STRICT_CSP = (
    "default-src 'none'; "
    "img-src 'self' data: https:; "
    "style-src 'self'; "
    "script-src 'none'; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

DEV_DOCS_CSP = (
    "default-src 'self' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https:; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "font-src 'self' data: https://cdn.jsdelivr.net; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

_DOC_PATHS = {"/docs", "/redoc", "/openapi.json"}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        settings = get_settings()
        path = request.url.path
        if settings.is_production:
            response.headers["Content-Security-Policy"] = STRICT_CSP
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        elif path in _DOC_PATHS:
            response.headers["Content-Security-Policy"] = DEV_DOCS_CSP
        else:
            response.headers["Content-Security-Policy"] = STRICT_CSP
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return response
