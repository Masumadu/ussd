import inspect
import uuid
from collections import defaultdict
from datetime import datetime
from operator import itemgetter
from pprint import pprint
from typing import Dict, Optional

import requests
from fastapi import status
from requests import Response, exceptions

from app.core.exceptions import AppException
from app.core.log import get_error_context, get_full_class_name
from config import settings

from .keycloak_service import KeycloakAuthService
from .redis_service import RedisService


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
            url=f"{settings.auth_service_base_url}/ussd/login_ussd",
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
            url=f"{settings.auth_service_base_url}/customer/refresh_token",
            method="post",
            json={"refresh_token": refresh_token},
        )
        response_data: Dict[str, str] = response.json()
        return {
            "access_token": response_data.get("access_token"),
            "refresh_token": response_data.get("refresh_token"),
        }

    def get_customer_data(self, phone: str) -> dict:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.auth_service_base_url}/ussd/fetch_customer_details/{phone}",
            method="get",
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        return response.json()

    def get_customer_address(self, phone: str) -> tuple:
        """Verify users account in NewGas"""
        addresses, data_fields = [], []
        customer_data = self.get_customer_data(phone)
        customer_addresses = customer_data.get("addresses", [])
        for address in customer_addresses:
            data = {
                "id": address.get("address_id"),
                "code": address.get("address_code"),
                "street": address.get("street"),
                "area": address.get("area"),
                "district": address.get("district"),
                "label": f"{address.get('address_code')} {address.get('area')}",
            }
            data_fields = list(data.keys())
            addresses.append(data)
        return addresses, data_fields

    def create_lead(self, obj_data: dict) -> Dict[str, str]:
        """Create a lead on NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.auth_service_base_url}/ussd/customer_registration/",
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

    def get_cash_deposit_cylinders(self, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        cylinder_data, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/productstyles/productstyles_cylinders/?is_active=true",  # noqa
            method="get",
            headers=self.get_headers(kwargs),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        for key, value in response.json().items():
            material: str = value.get("product_style_material")
            size: str = value.get("product_weight")
            unit: str = value.get("product_measuring_unit")
            if material and size and unit:
                data = {
                    "id": key,
                    "size": int(size),
                    "material": material,
                    "unit": unit,
                    "label": f"{size}{unit} {material.capitalize()}",
                }
                data_fields = list(data.keys())
                cylinder_data[material].append(data)
        return self.sort_cylinder_by_size(cylinder_data), data_fields

    def get_cylinder_deposit_cylinders(self, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        cylinder_data, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/exchangeproductstyles/exchangeproductstyles_cylinders/?is_active=true",  # noqa
            method="get",
            headers=self.get_headers(kwargs),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        for key, value in response.json().items():
            material: str = value.get("exchange_product_style_material")
            size: str = value.get("exchange_weight")
            unit: str = value.get("exchange_measuring_unit")
            if material and size and unit:
                data = {
                    "id": key,
                    "size": int(size),
                    "material": material,
                    "unit": unit,
                    "label": f"{size}{unit} {material.capitalize()}",
                }
                data_fields = list(data.keys())
                cylinder_data[material].append(data)
        return self.sort_cylinder_by_size(cylinder_data), data_fields

    def get_customer_deposits(self, **kwargs) -> list:
        """Verify users account in NewGas"""
        cylinder_data, _ = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/customer_deposit_token/{kwargs.get('user_id')}/refill_cylinders?customer_address_id={kwargs.get('address_id')}",  # noqa
            method="get",
            headers=self.get_headers(kwargs),
        )
        self.handle_response(
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        for key, value in response.json().items():
            material: str = value.get("exchange_product_style_material")
            size: str = value.get("exchange_weight")
            unit: str = value.get("exchange_measuring_unit")
            if material and size and unit:
                data = {
                    "id": key,
                    "size": int(size),
                    "material": material,
                    "unit": unit,
                    "label": f"{size}{unit} {material.capitalize()}",
                }
                list(data.keys())
                cylinder_data[material].append(data)
        print("this is the cylinder data ", self.sort_cylinder_by_size(cylinder_data))
        return self.sort_cylinder_by_size(cylinder_data)

    def get_refill_cylinders(self, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        refill_cylinders = []
        temp, _ = self.get_cash_deposit_cylinders(**kwargs)
        customer_deposits = [temp[0]]
        print("this is the temp deposit ", customer_deposits)
        newgas_cylinders, data_fields = self.get_cash_deposit_cylinders(**kwargs)
        pprint(newgas_cylinders)
        for deposit in customer_deposits:
            for cylinder in newgas_cylinders:
                if deposit.get("material").lower() == cylinder.get(
                    "material"
                ).lower() and deposit.get("size") >= cylinder.get("size"):
                    cost_details, _ = self.order_cost_details(
                        cylinder=cylinder.get("id"), type_="exchange", **kwargs
                    )
                    cylinder["gas_cost"] = cost_details.get("gas_cost")
                    refill_cylinders.append(cylinder)
        print("this is the refill cylinders for ", customer_deposits)
        pprint(refill_cylinders)
        return refill_cylinders, data_fields

    # noinspection PyMethodMayBeStatic
    def sort_cylinder_by_size(self, cylinders: dict):
        sorted_cylinders = []
        cylinders = dict(sorted(cylinders.items(), reverse=True))
        for _, value in cylinders.items():
            sorted_cylinders.extend(sorted(value, key=itemgetter("size")))
        return sorted_cylinders

    def get_delivery_type(self, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        delivery_types, data_fields = [], []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/delivery_type?is_active=True&is_deleted=False",  # noqa
            method="get",
            headers=self.get_headers(kwargs),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        newgas_delivery_type = response.json().get("items", [])
        for delivery in newgas_delivery_type:
            data = {
                "id": delivery.get("id"),
                "type": delivery.get("type"),
                "cost": delivery.get("delivery_cost"),
                "description": delivery.get("description"),
                "label": f"{delivery.get('type')} Delivery",
            }
            data_fields = list(data.keys())
            delivery_types.append(data)
        return delivery_types, data_fields

    def get_regular_delivery_time_slots(self, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        time_slots, data_fields = [], []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.location_service_base_url}/timeslots?is_active=True&is_deleted=False",  # noqa
            method="get",
            headers=self.get_headers(kwargs),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        delivery_time_slots = response.json().get("items", [])
        for slot in delivery_time_slots:
            data = {
                "id": slot.get("id"),
                "start": slot.get("start_time"),
                "end": slot.get("end_time"),
                "label": f"{slot.get('start_time')} AM - {slot.get('end_time')} PM",
            }
            data_fields = list(data.keys())
            time_slots.append(data)
        return time_slots, data_fields

    def order_cost_details(self, cylinder: str, type_: str, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/customers/cost_details_by_product_style/?product_style_id={cylinder}&order_type={type_}",  # noqa
            method="get",
            headers=self.get_headers(kwargs),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        response_data = response.json()
        data = {
            "deposit_cost": response_data.get("deposit_cost"),
            "gas_cost": response_data.get("gas_cost"),
            "total_amount": response_data.get("payable_amount"),
        }
        return data, list(data.keys())

    def place_order(self, data: dict, **kwargs) -> dict:
        """Verify users account in NewGas"""
        print("this is the cylinder ", data.get("newgas_cylinder"))
        data = {
            "customer_id": data.get("user_id"),
            "customer_phone": data.get("phone"),
            "product_style_id": data.get("newgas_cylinder").get("id"),
            "previous_product_style_id": data.get("exchange_cylinder", {}).get("id"),
            "order_type": data.get("order_type"),
            "quantity": 1,
            "delivery_type_id": data.get("delivery").get("id"),
            "delivery_address_id": data.get("address").get("id"),
            "delivery_cost_to_company": data.get("delivery").get("cost"),
            "delivery_status": "created",
            "preferred_delivery_date": str(datetime.now()),
            "preferred_delivery_slot": data.get("delivery_option", {}).get("id"),
        }
        print("this is the order data ", data)
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/combined_order",
            method="post",
            headers=self.get_headers(kwargs),
            json=self.remove_none_fields(data),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        response_data = response.json()
        print("this is the order response ", response_data)
        return {
            "order_id": response_data.get("transaction").get("order_id"),
            "invoice": response_data.get("transaction").get("invoice_number"),
            "payable_amount": response_data.get("transaction").get("payable_amount"),
            "cylinder_id": response_data.get("cart").get("product_style_id"),
            "quantity": response_data.get("cart").get("quantity"),
            "delivery_id": response_data.get("delivery").get("delivery_id"),
        }

    def get_order_details(self, order_id: str, **kwargs) -> dict:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/order/{order_id}/receipt/details",
            method="get",
            headers=self.get_headers(kwargs),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        response_data = response.json()
        none_value = "111111"
        return {
            "order_id": response_data.get("order_id"),
            "reference": response_data.get("order_unique_number") or none_value,
            "status": response_data.get("order_status") or none_value,
            "transaction_id": response_data.get("transaction_id") or none_value,
            "pin": response_data.get("order_otp") or none_value,
            "eta": response_data.get("eta") or none_value,
        }

    def cancel_order(self, order_id: str, **kwargs) -> bool:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/{order_id}/cancel_order",
            method="patch",
            json={
                "order_status": "cancelled_by_customer",
                "cancellation_reason_title": "Other",
                "cancellation_reason_comment": "-",
            },
            headers=self.get_headers(kwargs),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        return True

    def customer_depos(self, obj_data: dict) -> dict:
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

    def verify_payment_phone(self, **kwargs) -> bool:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/remcash/validate_phone_number?phone_number={kwargs.get('phone')}",  # noqa
            method="get",
            headers=self.get_headers(kwargs),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        return response.json()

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
            url=f"{'USER_DETAIL_URL'}/{obj_data.get('phone')}",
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
        token = self.keycloak_auth_service.get_access_token(
            cache_key=obj_data.get("user_id"),
            access_func=self.get_token,
            refresh_func=self.refresh_token,
            phone=obj_data.get("phone"),
        )
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        return headers

    def remove_none_fields(self, data: dict):
        return {key: value for key, value in data.items() if value not in ["", None]}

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
                method=method,
                url=url,
                headers=headers,
                json=self.remove_none_fields(json) if json else json,
                data=data,
            )
        except exceptions.RequestException as exc:
            raise AppException.InternalServerException(
                error_message=f"NewgasError({exc})",
                error_code="NG-RQ-E500",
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
                error_message=f"NewGasRequestError{response.status_code, response.json()}",
                error_code=f"NG-RS-E{response.status_code}",
            )
        return response
