import inspect
import uuid
from collections import defaultdict
from operator import itemgetter
from typing import Dict, Optional

import requests
from fastapi import status
from requests import Response, exceptions

from app.core.exceptions import AppException
from app.core.log import get_error_context, get_full_class_name
from config import settings

from .keycloak_service import KeycloakAuthService
from .redis_service import RedisService

ACCESS_TOKEN_URL = f"{settings.auth_service_base_url}/ussd/login_ussd"
REFRESH_TOKEN_URL = f"{settings.auth_service_base_url}/customer/refresh_token"
USER_DETAIL_URL = f"{settings.auth_service_base_url}/ussd/fetch_customer_details"
LEAD_URL = f"{settings.auth_service_base_url}/ussd/customer_registration/"
PRODUCT_STYLE = (
    f"{settings.product_service_base_url}/productstyles/productstyles_cylinders/"
)
DELIVERY_TYPE = f"{settings.order_service_base_url}/delivery_type"
DELIVERY_TIME_SLOT = f"{settings.location_service_base_url}/timeslots"


class NewgasService:
    """
    This class is an intermediary between this service and NewGas service.
    It makes API calls to the NewGas service on behalf of the user.
    """

    def __init__(
        self, redis_service: RedisService, keycloak_auth_service: KeycloakAuthService
    ):
        self.redis_service = redis_service
        self.keycloak_auth_service = keycloak_auth_service

    def get_token(self, phone: str) -> Dict[str, str]:
        """Get token from NewGas"""

        response: Response = self.send_request_to_newgas(
            url=ACCESS_TOKEN_URL,
            method="post",
            json={"phone": phone},
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_400_BAD_REQUEST],
        )
        response_data: Dict[str, str] = response.json()
        return {
            "access_token": response_data.get("access_token"),
            "refresh_token": response_data.get("refresh_token"),
        }

    def refresh_token(self, refresh_token: str) -> Dict[str, str]:
        """Refresh the access token using a refresh token"""

        response: Response = self.send_request_to_newgas(
            url=REFRESH_TOKEN_URL, method="post", json={"refresh_token": refresh_token}
        )
        response_data: Dict[str, str] = response.json()
        return {
            "access_token": response_data.get("access_token"),
            "refresh_token": response_data.get("refresh_token"),
        }

    def get_customer_data(self, phone: str) -> dict:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{USER_DETAIL_URL}/{phone}",
            method="get",
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        return response.json()

    def get_customer_address(self, phone: str) -> list:
        """Verify users account in NewGas"""
        addresses = []
        customer_data = self.get_customer_data(phone)
        customer_addresses = customer_data.get("addresses", [])
        for address in customer_addresses:
            gp_address = address.get("ghana_post_address")
            addresses.append(
                {
                    "id": address.get("id"),
                    "code": gp_address.get("address_code"),
                    "street": gp_address.get("street"),
                    "area": gp_address.get("area"),
                    "district": gp_address.get("district"),
                    "label": f"{gp_address.get('address_code')} {gp_address.get('area')}",
                }
            )
        return addresses

    def create_lead(self, obj_data: dict) -> Dict[str, str]:
        """Create a lead on NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=LEAD_URL,
            method="post",
            json={
                "name": obj_data.get("name"),
                "phone": obj_data.get("phone"),
                "location": obj_data.get("location"),
            },
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(response=response, success=status.HTTP_201_CREATED)
        return response.json()

    def get_cylinder_styles(self) -> list:
        """Verify users account in NewGas"""
        cylinder_data = defaultdict(list)
        response: Response = self.send_request_to_newgas(
            url=f"{PRODUCT_STYLE}?is_active=true",
            method="get",
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        for key, value in response.json().items():
            material = value.get("product_style_material")
            size = value.get("product_weight")
            unit = value.get("product_measuring_unit")
            if material and size and unit:
                cylinder_data[material].append(
                    {
                        "id": key,
                        "size": int(size),
                        "unit": unit,
                        "label": f"{size}{unit} {material}",
                    }
                )
        return self.sort_cylinder_by_size(cylinder_data)

    # noinspection PyMethodMayBeStatic
    def sort_cylinder_by_size(self, cylinders: dict):
        sorted_cylinders = []
        for _, value in cylinders.items():
            sorted_cylinders.extend(sorted(value, key=itemgetter("size")))
        return sorted_cylinders

    def get_delivery_type(self) -> list:
        """Verify users account in NewGas"""
        delivery_types = []
        response: Response = self.send_request_to_newgas(
            url=f"{DELIVERY_TYPE}?is_active=True&is_deleted=False",
            method="get",
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        newgas_delivery_type = response.json().get("items", [])
        for delivery in newgas_delivery_type:
            delivery_types.append(
                {
                    "id": delivery.get("id"),
                    "type": delivery.get("type"),
                    "cost": delivery.get("delivery_cost"),
                    "description": delivery.get("description"),
                    "label": f"{delivery.get('type')} Delivery",
                }
            )
        return delivery_types

    def get_regular_delivery_time_slots(self) -> list:
        """Verify users account in NewGas"""
        time_slots = []
        response: Response = self.send_request_to_newgas(
            url=f"{DELIVERY_TIME_SLOT}?is_active=True&is_deleted=False",
            method="get",
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        delivery_time_slots = response.json().get("items", [])
        for slot in delivery_time_slots:
            time_slots.append(
                {
                    "id": slot.get("id"),
                    "start": slot.get("start_time"),
                    "end": slot.get("end_time"),
                    "label": f"{slot.get('start_time')} AM - {slot.get('end_time')} PM",
                }
            )
        return time_slots

    def user_deposit(self, obj_data: dict) -> dict:
        """Verify users account in NewGas"""
        # response: Response = self.send_request_to_newgas(
        #     url=f"{USER_DETAIL_URL}/{obj_data.get('phone')}", method="get",
        # )
        # self.handle_response(
        #     response=response,
        #     success=status.HTTP_200_OK,
        #     failure=[status.HTTP_404_NOT_FOUND]
        # )
        # return response.json()
        return {"id": str(uuid.uuid4())}

    def create_cash_deposit_order(self, data: dict) -> Dict[str, str]:
        """
        Refresh the access token using a refresh token.

        :return: A dictionary containing the token and refresh token.
        :rtype: dict[str, str]
        :raises AssertionError: If the refresh token is missing.
        """

        response: Response = self.send_request_to_newgas(
            method="post", url="url", data=data
        )
        data: Dict[str, str] = response.json()
        return {
            "access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token"),
        }

    def create_refill_order(self, data: dict) -> Dict[str, str]:
        """Refresh the access token using a refresh token"""

        response: Response = self.send_request_to_newgas(
            method="post", url="url", data=data
        )
        data: Dict[str, str] = response.json()
        return {
            "access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token"),
        }

    def user_upgrade(self, obj_data: dict) -> dict:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{USER_DETAIL_URL}/{obj_data.get('phone')}",
            method="get",
        )
        self.handle_response(
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        return response.json()

    def upgrade_user_deposit(self, data: dict) -> Dict[str, str]:
        """Refresh the access token using a refresh token"""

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

        token = self.keycloak_auth_service.get_access_token(
            cache_key=obj_data.get("user_id"),
            func=self.get_token,
            phone=obj_data.get("phone"),
        )
        headers = {
            "Authorization": f"Bearer {token}",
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
            return requests.request(
                method=method, url=url, headers=headers, json=json, data=data
            )
        except exceptions.RequestException as exc:
            raise AppException.InternalServerException(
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

    def handle_response(
        self, response: Response, success: int, failure: list = None
    ) -> Response:
        """Check status code and raise appropriate exception"""
        failure = failure or []
        if response.status_code in failure:
            raise AppException.BadRequestException(
                error_message=f"NewGasRequestError{response.status_code, response.json()}"
            )
        elif response.status_code != success:
            raise AppException.InternalServerException(
                error_message=f"NewGasRequestError{response.status_code, response.json()}"
            )
        return response
