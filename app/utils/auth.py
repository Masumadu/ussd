import base64
import os

from fastapi import Request, Response, status
from fastapi.exceptions import HTTPException
from fastapi.security import HTTPBasic
from fastapi.security.api_key import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware

from config import settings

security_scheme = HTTPBasic()


class TokenAuthentication(APIKeyHeader):
    def __init__(self):
        self.allowed_tokens = [settings.mtn_ussd_app_key]
        super().__init__(name="token", auto_error=False)

    async def __call__(self, request: Request):
        token: str = await super().__call__(request)
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="authentication required",
            )
        elif token not in self.allowed_tokens:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="invalid authentication token",
            )
        return token


class BasicAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.security_scheme = security_scheme

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ["/", "/docs", "/redoc", "/openapi.json"]:
            credentials = request.headers.get("Authorization")
            if credentials is None or not self._validate_credentials(credentials):
                return Response(
                    "Incorrect Username or Password",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    headers={"WWW-Authenticate": "Basic"},
                )
        response = await call_next(request)
        return response

    def _validate_credentials(self, credentials: str) -> bool:
        try:
            scheme, credentials = credentials.split(" ", 1)
            if scheme.lower() != "basic":
                return False
            credentials = base64.b64decode(credentials).decode("utf-8")
            username, password = credentials.split(":", 1)
            return username == os.getenv("DOC_USERNAME") and password == os.getenv(
                "DOC_PASSWORD"
            )
        except (ValueError, TypeError):
            return False
