import inspect
import json
from typing import Callable, Dict

import jwt
import requests
from jwt.exceptions import ExpiredSignatureError, PyJWTError
from requests import Response, exceptions

from app.core.exceptions import AppException
from app.core.log import get_error_context, get_full_class_name
from app.core.service_interfaces import AuthServiceInterface
from config import settings

from .redis_service import RedisService

CLIENT_ID = settings.keycloak_client_id
CLIENT_SECRET = settings.keycloak_client_secret
URI = settings.keycloak_uri
REALM_PREFIX = f"realms/{settings.keycloak_realm}"
TOKEN_ENDPOINT = "protocol/openid-connect/token"
INTROSPECTION_ENDPOINT = f"{TOKEN_ENDPOINT}/introspect"
JWT_ISSUER: str = f"{URI}/{REALM_PREFIX}"


class KeycloakAuthService(AuthServiceInterface):
    """
    This class is an intermediary between this service and the IAM service i.e. Keycloak.
    It makes authentication and authorization API calls to the IAM service on
    behalf of the application. Use this class when authenticating an entity.
    """

    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service

    def get_token(self) -> dict:
        """
        Login to Keycloak and return token.

        :param:
        :type:
        :return: A dictionary containing token and refresh token.
        :rtype: dict[str, str]
        :raises AssertionError: If request data is missing or not a dict.
        """

        keycloak_response: Response = self.send_request_to_keycloak(
            url=f"{URI}/{REALM_PREFIX}/{TOKEN_ENDPOINT}",
            method="POST",
            data={
                "grant_type": "client_credentials",
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
            },
        )
        tokens_data: dict = keycloak_response.json()
        return {
            "access_token": tokens_data.get("access_token"),
            "refresh_token": tokens_data.get("refresh_token"),
        }

    def refresh_token(self, refresh_token: str) -> Dict[str, str]:
        """
        Refresh the access token using a refresh token.

        :param refresh_token: A string containing the refresh token.
        :type refresh_token: str
        :return: A dictionary containing the token and refresh token.
        :rtype: dict[str, str]
        :raises AssertionError: If the refresh token is missing.
        """
        assert refresh_token, "refresh token arg cannot be none"

        request_data: Dict[str, str] = {
            "grant_type": "refresh_token",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "refresh_token": refresh_token,
        }
        introspection: dict = self._token_introspection(refresh_token)
        if not introspection.get("active"):
            raise AppException.BadRequestException(
                error_message="refresh token is not active"
            )
        url: str = f"{URI}/{REALM_PREFIX}/{TOKEN_ENDPOINT}"
        keycloak_response: Response = self.send_request_to_keycloak(
            method="post", url=url, data=request_data
        )
        data: Dict[str, str] = keycloak_response.json()
        return {
            "access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token"),
        }

    def decode_token(self, token: str) -> dict:
        """
        decode the access token.

        :param token: A string containing the token.
        :type token: str
        :return: A dictionary containing the token and refresh token.
        :rtype: dict[str, str]
        :raises AssertionError: If the token is missing.
        """
        assert token, "decode token arg cannot be none"

        public_key = f"-----BEGIN PUBLIC KEY-----\n{''.join(settings.jwt_public_key.split())}\n-----END PUBLIC KEY-----"  # noqa
        payload: dict = jwt.decode(
            jwt=token,
            key=public_key,
            algorithms=settings.jwt_algorithms,
            audience="account",
            issuer=JWT_ISSUER,
        )
        return payload

    def _token_introspection(self, token) -> dict:
        response: Response = self.send_request_to_keycloak(
            url=f"{URI}/{REALM_PREFIX}/{INTROSPECTION_ENDPOINT}",
            method="post",
            data={
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "token": token,
            },
        )
        return response.json()

    def get_access_token(
        self,
        cache_key: str,
        access_func: Callable,
        refresh_func: Callable,
        **kwargs,
    ) -> str:
        """
        Login as a client into Keycloak and retrieve access token.
        """
        # check if token data is cache on redis
        token_data: str = self.redis_service.get(cache_key)
        if not token_data:
            # request for new token data
            token_data: dict = access_func(**kwargs)
        else:
            # deserialize the token data
            token_data: dict = json.loads(token_data)
            # check if access token is expired
            if not self.expired_token(token_data.get("access_token")):
                return token_data.get("access_token")
            else:
                try:
                    # token_data: dict = self.refresh_token(
                    #     token_data.get("refresh_token")
                    # )
                    token_data: dict = refresh_func(token_data.get("refresh_token"))
                except AppException.BadRequestException:
                    token_data: dict = access_func(**kwargs)
        # cache token data on redis
        self.redis_service.set(cache_key, json.dumps(token_data), 900)
        return token_data.get("access_token")

    # noinspection PyMethodMayBeStatic
    def expired_token(self, token) -> bool:
        try:
            self.decode_token(token)
            return False
        except ExpiredSignatureError:
            return True
        except PyJWTError as exc:
            raise AppException.BadRequestException(error_message=exc.args)

    def get_headers(self) -> dict:
        access_token = self.get_access_token(
            cache_key=CLIENT_SECRET,
            access_func=self.get_token,
            refresh_func=self.refresh_token,
        )
        print(access_token)
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

    # noinspection PyMethodMayBeStatic
    def send_request_to_keycloak(
        self,
        method: str,
        url: str,
        headers: dict = None,
        json_: dict = None,
        data: dict = None,
    ) -> Response:
        """
        Sends a request to the Keycloak server.

        :param method: HTTP method for the request.
        :type method: str
        :param url: URL of the request.
        :type url: str
        :param headers: Headers for the request.
        :type headers: dict
        :param json_: JSON data for the request body.
        :type json_: dict
        :param data: Data for the request body.
        :type data: dict

        :return: Response object from the Keycloak server.
        :rtype: Response

        :raises AppException.ServiceRequestException: If an error occurs
        while connecting to the Keycloak server.
        """

        try:
            response = requests.request(
                method=method, url=url, headers=headers, json=json_, data=data
            )
            if response.status_code >= 300:
                raise AppException.InternalServerException(
                    error_message=f"KeycloakError({response.json()})",
                    error_code=f"NG-KCRS-E{response.status_code}",
                    context=get_error_context(
                        module=__name__,
                        method=inspect.currentframe().f_code.co_name,
                        calling_module=str(inspect.stack()[1]),
                        calling_method=inspect.currentframe().f_back.f_code.co_name,
                        error=response.json(),
                    ),
                )
            return response
        except exceptions.RequestException as exc:
            raise AppException.InternalServerException(
                error_message=f"KeycloakError({exc})",
                error_code="NG-KCRQ-E500",
                context=get_error_context(
                    exc_class=get_full_class_name(exc),
                    module=__name__,
                    method=inspect.currentframe().f_code.co_name,
                    calling_module=str(inspect.stack()[1]),
                    calling_method=inspect.currentframe().f_back.f_code.co_name,
                    error=str(exc),
                ),
            )
