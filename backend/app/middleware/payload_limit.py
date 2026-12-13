from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings


class PayloadLimitMiddleware(BaseHTTPMiddleware):
    """Reject oversized public submission bodies with HTTP 413 before JSON parsing."""

    async def dispatch(self, request: Request, call_next):
        if request.method == "POST" and request.url.path.startswith("/api/v1/public/"):
            max_bytes = get_settings().MAX_SUBMISSION_BYTES
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    if int(content_length) > max_bytes:
                        return JSONResponse(
                            status_code=413,
                            content={
                                "detail": f"Payload exceeds maximum allowed size of {max_bytes} bytes",
                                "code": "payload_too_large",
                            },
                        )
                except ValueError:
                    return JSONResponse(
                        status_code=400,
                        content={"detail": "Invalid Content-Length header", "code": "invalid_header"},
                    )

            body = await request.body()
            if len(body) > max_bytes:
                return JSONResponse(
                    status_code=413,
                    content={
                        "detail": f"Payload exceeds maximum allowed size of {max_bytes} bytes",
                        "code": "payload_too_large",
                    },
                )

        return await call_next(request)
