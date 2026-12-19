from typing import Any, Optional
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.core.logging import get_logger

logger = get_logger(__name__)

class AppError(Exception):
    def __init__(self, message: str, *, code: str = "app_error", status_code: int = 400, details: Any = None):
        self.message, self.code, self.status_code, self.details = message, code, status_code, details
        super().__init__(message)

class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", **kw):
        super().__init__(message, code=kw.pop("code", "not_found"), status_code=404, **kw)

class ConflictError(AppError):
    def __init__(self, message: str = "Conflict", **kw):
        super().__init__(message, code=kw.pop("code", "conflict"), status_code=409, **kw)

class UnauthorizedError(AppError):
    def __init__(self, message: str = "Not authenticated", **kw):
        super().__init__(message, code=kw.pop("code", "unauthorized"), status_code=401, **kw)

class ForbiddenError(AppError):
    def __init__(self, message: str = "Forbidden", **kw):
        super().__init__(message, code=kw.pop("code", "forbidden"), status_code=403, **kw)

class RateLimitError(AppError):
    def __init__(self, message: str = "Rate limit exceeded", **kw):
        super().__init__(message, code=kw.pop("code", "rate_limited"), status_code=429, **kw)

def _body(code, message, details=None):
    b = {"error": {"code": code, "message": message}}
    if details is not None:
        b["error"]["details"] = details
    return b

def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details))
    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        return JSONResponse(status_code=exc.status_code, content=_body("http_error", str(exc.detail)))
    @app.exception_handler(RequestValidationError)
    async def _val(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content=_body("validation_error", "Request validation failed", exc.errors()))
    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        logger.exception("Unhandled %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content=_body("internal_error", "An unexpected error occurred"))
