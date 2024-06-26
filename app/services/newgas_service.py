import inspect
import json
from typing import Dict, Optional

import requests
from jose import jwt
from jose.exceptions import ExpiredSignatureError, JWTError
from requests import Response, exceptions

from app import constants
from app.core.exceptions import AppException
from app.core.log import get_error_context, get_full_class_name
from app.models import UserModel
from config import settings

from .redis_service import RedisService

ACCESS_TOKEN_URL = f"{settings.auth_service_base_url}/customer/login"
REFRESH_TOKEN_URL = f"{settings.auth_service_base_url}/customer/refresh_token"
CREATE_USER_URL = f"{settings.auth_service_base_url}/customer"
USER_DETAIL_URL = f"{settings.auth_service_base_url}/customer/id/details"
RESET_PIN_URL = f"{settings.auth_service_base_url}/customer/id/reset"
GHANA_POST_URL = f"{settings.loc_service_base_url}/ghana_post_address/search/address"
USER_LOCATION_URL = f"{settings.loc_service_base_url}/customer/customer_id/address"


class NewgasService:
    """
    This class is an intermediary between this service and NewGas service.
    It makes API calls to the NewGas service on behalf of the user.
    """

    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service

    def get_token(self, phone: str, pin: str) -> Dict[str, str]:
        """Get token from NewGas"""

        response: Response = self.send_request_to_newgas(
            url=ACCESS_TOKEN_URL, method="post", json={"phone": phone, "pin": pin}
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
        """

        response: Response = self.send_request_to_newgas(
            url=REFRESH_TOKEN_URL, method="post", json={"refresh_token": refresh_token}
        )
        data: Dict[str, str] = response.json()
        return {
            "access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token"),
        }

    def account_login(self, user_id: str, phone: str, pin: str) -> str:
        """
        Login as a user into NewGas and retrieve access and refresh token.
        """
        # check if token data is cache on redis
        token_data: str = self.redis_service.get(user_id)
        if not token_data:
            # request for new token data
            token_data: dict = self.get_token(
                phone=phone, pin=UserModel.decrypt_text(phone, pin)
            )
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
                    token_data: dict = self.get_token(
                        phone=phone, pin=UserModel.decrypt_text(phone, pin)
                    )
        # cache token data on redis
        self.redis_service.set(str(user_id), json.dumps(token_data))
        return token_data.get("access_token")

    # noinspection PyMethodMayBeStatic
    def _expired_token(self, token: str) -> bool:
        """
        Check if token has expired or not
        """

        try:
            jwt.decode(
                token=token,
                key="",
                options={"verify_signature": False},
                audience="account",
            )
            return False
        except ExpiredSignatureError:
            return True
        except JWTError as exc:
            raise AppException.BadRequestException(error_message=exc.args)

    def create_user(self, obj_data: dict) -> dict:
        """
        Create a user account in NewGas
        """
        response: Response = self.send_request_to_newgas(
            url=CREATE_USER_URL,
            method="post",
            json={"phone": obj_data.get("phone"), "pin": obj_data.get("pin")},
        )
        return response.json()

    def verify_user(self, obj_data: dict) -> dict:
        """Verify users account in NewGas"""

        response: Response = self.send_request_to_newgas(
            url=USER_DETAIL_URL.replace("id", obj_data.get("newgas_user_id")),
            method="post",
            headers=self.get_headers(obj_data),
        )
        return response.json()

    def reset_pin(self, obj_data: dict) -> dict:
        """Reset users account pin in NewGas"""

        response: Response = self.send_request_to_newgas(
            url=USER_DETAIL_URL.replace("id", obj_data.get("newgas_user_id")),
            method="post",
            json={"pin": obj_data.get("pin")},
        )
        return response.json()

    def verify_location(self, obj_data: dict) -> dict:
        """Verify user address"""

        response: Response = self.send_request_to_newgas(
            url=GHANA_POST_URL,
            method="post",
            data={"gp_address_code": obj_data.get("address_code")},
            headers=self.get_headers(obj_data),
        )
        return response.json()

    def create_user_location(self, obj_data: dict) -> dict:
        """Create user location in NewGas"""

        response: Response = self.send_request_to_newgas(
            url=GHANA_POST_URL,
            method="post",
            json={
                "gp_address_id": obj_data.get("newgas_gp_address_id"),
                "customer_id": obj_data.get("newgas_user_id"),
                "name": obj_data.get("name"),
                "phone": obj_data.get("phone"),
            },
            headers=self.get_headers(obj_data),
        )
        return response.json()

    def create_cash_deposit_order(self, data: dict) -> Dict[str, str]:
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

    def create_refill_order(self, data: dict) -> Dict[str, str]:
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

    def upgrade_user_deposit(self, data: dict) -> Dict[str, str]:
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

    def get_headers(self, obj_data: dict) -> dict:
        assert isinstance(obj_data, dict), "get_headers arg not a dict"
        assert obj_data, "get_headers arg cannot be none"

        headers = {
            "Authorization": "Bearer "
            + self.account_login(
                user_id=obj_data.get("user_id"),
                phone=obj_data.get("phone"),
                pin=obj_data.get("pin"),
            ),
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
