from fastapi import Request, status
from fastapi.exceptions import HTTPException
from fastapi.security.api_key import APIKeyHeader

from config import settings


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
