import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.middleware.payload_limit import PayloadLimitMiddleware
from app.routers import auth, dashboard, health, jobs, public, system, widgets

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("flyrank.api")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="Embeddable Widget & Lead-Capture Platform API",
    )

    # Order matters: PayloadLimitMiddleware runs inside CORSMiddleware so 413 responses get CORS headers.
    app.add_middleware(PayloadLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["ETag", "Retry-After", "X-Widget-Bundle-Version"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": "Validation failed for request payload",
                "code": "validation_error",
                "errors": [
                    {
                        "loc": [str(part) for part in err.get("loc", [])],
                        "msg": err.get("msg", "Invalid value"),
                        "type": err.get("type", "value_error"),
                    }
                    for err in exc.errors()
                ],
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(_request: Request, exc: StarletteHTTPException):
        headers = getattr(exc, "headers", None)
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=headers,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error", "code": "internal_error"},
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(widgets.router)
    app.include_router(public.router)
    app.include_router(dashboard.router)
    app.include_router(jobs.router)
    app.include_router(system.router)

    return app


app = create_app()
