"""FastAPI application factory and lifespan wiring."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.aws_clients import AWSClients, create_aws_clients
from app.bootstrap import ensure_aws_resources, seed_admin_user
from app.config import Settings, get_settings
from app.db.audit_repo import AuditRepository
from app.db.images_repo import ImagesRepository
from app.db.notifications_repo import NotificationsRepository
from app.db.users_repo import UsersRepository
from app.logging_config import configure_logging
from app.middleware import SecurityAndObservabilityMiddleware, SlidingWindowRateLimiter
from app.routers import admin, analytics, auth, images, notifications, system
from app.services.email_service import EmailService
from app.services.moderation_service import ModerationService
from app.services.storage_service import StorageService
from app.services.ws_manager import WebSocketManager


def _should_use_in_process_moto(settings: Settings) -> bool:
    return (
        settings.app_env == "development"
        and settings.moderation_mock
        and not settings.aws_access_key_id
        and not settings.aws_endpoint_url
    )


def create_app(
    settings_override: Settings | None = None,
    clients_override: AWSClients | None = None,
) -> FastAPI:
    settings = settings_override or get_settings()
    settings.validate_production_guards()
    configure_logging(settings)

    use_local_moto = clients_override is None and _should_use_in_process_moto(settings)
    moto_ctx = None
    if use_local_moto:
        from moto import mock_aws

        moto_ctx = mock_aws()
        moto_ctx.start()

    clients = clients_override or create_aws_clients(settings)
    users_repo = UsersRepository(clients.dynamodb_resource, settings.users_table_name)
    images_repo = ImagesRepository(clients.dynamodb_resource, settings.images_table_name)
    audit_repo = AuditRepository(clients.dynamodb_resource, settings.audit_table_name)
    notifications_repo = NotificationsRepository(
        clients.dynamodb_resource, settings.notifications_table_name
    )

    limiter = SlidingWindowRateLimiter()
    ws_manager = WebSocketManager()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        ensure_aws_resources(clients, settings)
        seed_admin_user(users_repo, settings)
        yield
        if moto_ctx is not None:
            moto_ctx.stop()

    docs_url = None if settings.is_production else "/docs"
    redoc_url = None if settings.is_production else "/redoc"
    openapi_url = None if settings.is_production else "/openapi.json"

    app = FastAPI(
        title="Cloud-Based Automated Image Moderation Pipeline",
        version="1.0.0",
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.clients = clients
    app.state.users_repo = users_repo
    app.state.images_repo = images_repo
    app.state.audit_repo = audit_repo
    app.state.notifications_repo = notifications_repo
    app.state.use_local_s3_proxy = use_local_moto
    app.state.storage_service = StorageService(
        clients.s3, settings, use_local_proxy=use_local_moto
    )
    app.state.moderation_service = ModerationService(clients.rekognition, settings)
    app.state.email_service = EmailService(clients.ses, settings)
    app.state.ws_manager = ws_manager
    app.state.rate_limiter = limiter

    app.add_middleware(SecurityAndObservabilityMiddleware, settings=settings, limiter=limiter)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": "Validation failed", "errors": exc.errors()},
        )

    app.include_router(system.router)
    app.include_router(auth.router)
    app.include_router(images.router)
    app.include_router(analytics.router)
    app.include_router(notifications.router)
    app.include_router(admin.router)

    return app


app = create_app()
