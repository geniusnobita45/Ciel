"""
Ciel — Global Error Handler Middleware

Catches unhandled exceptions at the API boundary and returns
structured error responses instead of raw 500s.

SECURITY: Internal error details are only included when debug=True.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from config.constants import ERROR_HTTP_STATUS, ErrorCode
from config.settings import get_settings
from utils.logger import get_logger

logger = get_logger("api.middleware.error_handler")


class GlobalErrorHandlerMiddleware(BaseHTTPMiddleware):
    """Catches all unhandled exceptions and returns structured JSON errors."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        try:
            return await call_next(request)
        except Exception as e:
            settings = get_settings()

            logger.error(
                "unhandled_exception",
                path=request.url.path,
                method=request.method,
                error=str(e),
                error_type=type(e).__name__,
            )

            # Only expose internal details in debug mode
            detail = str(e) if settings.debug else "Contact system administrator."

            return JSONResponse(
                status_code=ERROR_HTTP_STATUS.get(
                    ErrorCode.INTERNAL_ERROR, 500
                ),
                content={
                    "request_id": None,
                    "status": "error",
                    "message": "An unexpected internal error occurred.",
                    "data": None,
                    "error": {
                        "code": ErrorCode.INTERNAL_ERROR,
                        "layer": "api",
                        "detail": detail,
                        "recoverable": False,
                    },
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
