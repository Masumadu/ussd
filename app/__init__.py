from logging.config import dictConfig

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from fastapi_pagination import add_pagination
from sqlalchemy.exc import DBAPIError
from starlette.middleware.cors import CORSMiddleware

from app import api, constants
from app.core.exceptions import (
    AppException,
    AppExceptionCase,
    app_exception_handler,
)
from app.core.log import log_config
from app.repositories import SubscriptionRepository
from app.services import MtnUssdService, RedisService
from config import settings

dictConfig(log_config())
swagger_doc_prefix = "ussd"


def create_app():
    app = FastAPI(
        title="NewGas Ussd Service",
        description="provides backend service for newgas ussd application",
        version="1.0.0",
        docs_url=f"/{swagger_doc_prefix}/docs",
        swagger_ui_oauth2_redirect_url=f"/{swagger_doc_prefix}/docs/oauth2-redirect",
        openapi_url=f"/{swagger_doc_prefix}/openapi.json",
    )
    register_middlewares(app)
    register_api_routers(app)
    register_extensions(app)
    register_event(app)
    return app


def register_api_routers(app: FastAPI):
    api.init_api_v1(app)

    @app.get("/", include_in_schema=False)
    def index():
        return RedirectResponse(f"/{swagger_doc_prefix}/docs")

    return None


def register_middlewares(app: FastAPI):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins.split("|"),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return None


def register_extensions(app: FastAPI):
    """Register extensions."""
    add_pagination(app)

    @app.exception_handler(HTTPException)
    def handle_http_exception(request, exc):
        return app_exception_handler.http_exception_handler(exc)

    @app.exception_handler(DBAPIError)
    def handle_db_exception(request, exc):
        return app_exception_handler.db_exception_handler(exc)

    @app.exception_handler(AppExceptionCase)
    def handle_app_exceptions(request, exc):
        return app_exception_handler.app_exception_handler(exc)

    @app.exception_handler(RequestValidationError)
    def handle_validation_exceptions(request, exc):
        return app_exception_handler.validation_exception_handler(exc)

    return None


def register_event(app: FastAPI):
    @app.on_event("startup")
    def startup():
        if settings.app_config == constants.PRODUCTION_ENVIRONMENT:
            MtnUssdService(
                redis_service=RedisService(),
                subscription_repository=SubscriptionRepository(),
            ).check_subscription()

    return None
