import inspect
import json
from typing import Any, Dict, Optional

import jwt
import requests
from jwt.exceptions import ExpiredSignatureError, PyJWTError
from requests import Response, exceptions

from app import constants
from app.core.exceptions import AppException
from app.core.log import get_error_context, get_full_class_name
from app.models import UserModel
from config import settings

from .redis_service import RedisService


class NewgasService:
    """
    This class is an intermediary between this service and the IAM service i.e. Keycloak.
    It makes authentication and authorization API calls to the IAM service on
    behalf of the application. Use this class when authenticating an entity.
    """

    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service

    def get_token(self, phone) -> Dict[str, str]:
        """
        Login to Keycloak and return token.

        :param obj_data: A dictionary containing username and password.
        :type obj_data: dict[str, str]
        :return: A dictionary containing token and refresh token.
        :rtype: dict[str, str]
        :raises AssertionError: If request data is missing or not a dict.
        """
        assert phone, "get token arg cannot be none"

        response: Response = self.send_request_to_newgas(
            method="post", url="url", json={"phone": phone, "pin": phone}
        )
        tokens_data: Dict[str, str] = response.json()
        result: Dict[str, str] = {
            "access_token": tokens_data.get("access_token"),
            "refresh_token": tokens_data.get("refresh_token"),
        }
        return result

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

        response: Response = self.send_request_to_newgas(
            method="post", url="url", json={"refresh_token": refresh_token}
        )
        data: Dict[str, str] = response.json()
        return {
            "access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token"),
        }

    def create_user(self) -> dict:
        response: Response = self.send_request_to_newgas(url="url", method="post")
        return response.json()

    def verify_user(self, obj_data: Dict[str, str]) -> Dict[str, str]:
        """
        Login to Keycloak and return token.

        :param obj_data: A dictionary containing username and password.
        :type obj_data: dict[str, str]
        :return: A dictionary containing token and refresh token.
        :rtype: dict[str, str]
        :raises AssertionError: If request data is missing or not a dict.
        """

        response: Response = self.send_request_to_newgas(method="post", url="url")
        tokens_data: Dict[str, str] = response.json()
        result: Dict[str, str] = {
            "access_token": tokens_data.get("access_token"),
            "refresh_token": tokens_data.get("refresh_token"),
        }
        return result

    def create_user_location(self, obj_data: dict) -> dict:
        """
        Create a user in Keycloak.

        :param obj_data: A dictionary containing user data.
        :type obj_data: dict
        :return: The ID of the created user.
        :rtype: str
        :raises AssertionError: If the request data is missing or not a dict.
        """
        assert obj_data, constants.ASSERT_OBJECT_IS_NULL
        assert isinstance(obj_data, dict), constants.ASSERT_OBJECT_NOT_A_DICT

        data: Dict[str, Any] = {
            "email": obj_data.get("email"),
            "username": obj_data.get("username"),
            "credentials": [
                {
                    "value": obj_data.get("password"),
                    "type": "password",
                    "temporary": False,
                }
            ],
            "enabled": True,
            "emailVerified": False,
            "access": {
                "manageGroupMembership": True,
                "view": True,
                "mapRoles": True,
                "impersonate": True,
                "manage": True,
            },
        }
        # reminder: create user
        response: Response = self.send_request_to_newgas(
            url="/users", method="post", data=data
        )
        return response.json()

    def create_order(self, data: dict) -> Dict[str, str]:
        """
        Refresh the access token using a refresh token.

        :param refresh_token: A string containing the refresh token.
        :type refresh_token: str
        :return: A dictionary containing the token and refresh token.
        :rtype: dict[str, str]
        :raises AssertionError: If the refresh token is missing.
        """
        assert data, constants.ASSERT_OBJECT_IS_NULL

        response: Response = self.send_request_to_newgas(
            method="post", url="url", data=data
        )
        data: Dict[str, str] = response.json()
        return {
            "access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token"),
        }

    def get_user_token(self, user: UserModel) -> str:
        """
        Login as a user into newgas and retrieve access token.
        """
        # check if token data is cache on redis
        token_data: str = self.redis_service.get(str(user.id))
        if not token_data:
            # request for new token data
            token_data: dict = self.get_token(phone=user.phone)
        else:
            # deserialize the token data
            token_data: dict = json.loads(token_data)
            # check if access token is expired
            if not self._expired_token(token_data.get("access_token")):
                return token_data.get("access_token")
            else:
                if not self._expired_token(token_data.get("refresh_token")):
                    token_data: dict = self.refresh_token(
                        token_data.get("refresh_token")
                    )
                else:
                    token_data: dict = self.get_token(phone=user.phone)
        # cache token data on redis
        self.redis_service.set(str(user.id), json.dumps(token_data))
        return token_data.get("access_token")

    # noinspection PyMethodMayBeStatic
    def _expired_token(self, token) -> bool:
        assert token, "expired token arg cannot be none"

        try:
            jwt.decode(
                jwt=token,
                algorithms=settings.jwt_algorithms,
                audience="account",
                verify=False,
            )
            return False
        except ExpiredSignatureError:
            return True
        except PyJWTError as exc:
            raise AppException.BadRequestException(error_message=exc.args)

    def get_newgas_headers(self, user: UserModel) -> dict:
        """
        Login as an admin user into Keycloak and use the access token as an
        authentication user.

        :return: Object of Keycloak headers.
        :rtype: dict
        """
        headers = {
            "Authorization": "Bearer " + self.get_user_token(user),
            "Content-Type": "application/json",
        }
        return headers

    # noinspection PyMethodMayBeStatic
    def send_request_to_newgas(
        self,
        method: str,
        url: str,
        headers: Optional[dict] = None,
        json: Optional[dict] = None,
        data: Optional[dict] = None,
    ) -> Response:
        """
        Sends a request to the newgas server.

        :param method: HTTP method for the request.
        :type method: str
        :param url: URL of the request.
        :type url: str
        :param headers: Headers for the request.
        :type headers: dict
        :param json: JSON data for the request body.
        :type json: dict
        :param data: Data for the request body.
        :type data: dict

        :return: Response object from the Keycloak server.
        :rtype: Response

        :raises AppException.ServiceRequestException: If an error occurs
        while connecting to the Keycloak server.
        """

        try:
            response = requests.request(
                method=method, url=url, headers=headers, json=json, data=data
            )
            if response.status_code >= 300:
                raise AppException.InternalServerException(
                    internal_code=400,
                    error_message=f"NewgasError({response.json()})",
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
                internal_code=400,
                error_message=f"NewgasError({exc})",
                context=get_error_context(
                    exc_class=get_full_class_name(exc),
                    module=__name__,
                    method=inspect.currentframe().f_code.co_name,
                    calling_module=str(inspect.stack()[1]),
                    calling_method=inspect.currentframe().f_back.f_code.co_name,
                    error=str(exc),
                ),
            )
