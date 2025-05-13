import inspect
from collections import defaultdict
from datetime import datetime, timezone
from operator import itemgetter
from typing import Dict, Optional

import requests
from fastapi import status
from requests import Response, exceptions

from app.core.exceptions import AppException
from app.core.log import get_error_context, get_full_class_name
from app.repositories import UserRepository
from app.services.keycloak_service import KeycloakAuthService
from app.services.redis_service import RedisService
from config import settings


class NewgasService:
    """
    This class is an intermediary between this service and NewGas service.
    It makes API calls to the NewGas service on behalf of the user.
    """

    def __init__(
        self,
        redis_service: RedisService,
        keycloak_auth_service: KeycloakAuthService,
        user_repository: UserRepository,
    ):
        self.redis_service = redis_service
        self.keycloak_auth_service = keycloak_auth_service
        self.user_repository = user_repository

    def verify_account(self, phone: str):
        """Verifies users availability in NewGas"""
        try:
            newgas_user = self.get_customer_data(phone)
            try:
                user = self.user_repository.update(
                    filter_params={"phone": phone},
                    obj_in={
                        "newgas_user_id": newgas_user.get("id"),
                        "is_kyc_completed": newgas_user.get("is_kyc_completed"),
                        "is_verified_by_newgas": newgas_user.get("is_kyc_completed"),
                        "last_active": datetime.now(tz=timezone.utc),
                    },
                )
            except AppException.NotFoundException:
                user = self.user_repository.create(
                    obj_in={
                        "phone": phone,
                        "newgas_user_id": newgas_user.get("id"),
                        "is_kyc_completed": newgas_user.get("is_kyc_completed"),
                        "is_verified_by_newgas": newgas_user.get("is_kyc_completed"),
                        "last_active": datetime.now(tz=timezone.utc),
                    }
                )
            return user
        except AppException.BadRequestException:
            return None

    def get_token(self, phone: str) -> Dict[str, str]:
        """Get user access token from NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.auth_service_base_url}/ussd/login_ussd",
            method="post",
            json={"phone": phone},
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(
            caller="get_token",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_400_BAD_REQUEST],
        )
        response_data: Dict[str, str] = response.json()
        print(f"GetToken({response_data})")
        return {
            "access_token": response_data.get("access_token"),
            "refresh_token": response_data.get("refresh_token"),
        }

    def refresh_token(self, refresh_token: str) -> Dict[str, str]:
        """Refresh the user's access token"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.auth_service_base_url}/customer/refresh_token",
            method="post",
            json={"refresh_token": refresh_token},
        )
        response_data: Dict[str, str] = response.json()
        print(f"RefreshToken({response_data})")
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
            caller="get_customer_data",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        print(f"CustomerData({response.json()})")
        return response.json()

    def get_customer_address(self, customer: dict) -> tuple:
        """Retrieve users address in NewGas"""
        addresses, data_fields = [], []
        customer_addresses = customer.get("addresses")
        print(f"CustomerAddress({customer_addresses})")
        for address in customer_addresses:
            data = {
                "id": address.get("address_id"),
                "code": address.get("address_code"),
                "street": address.get("street"),
                "area": address.get("area"),
                "district": address.get("district"),
                "label": f"{address.get('area')} ({address.get('address_code')})",
            }
            data_fields = list(data.keys())
            addresses.append(data)
        return addresses, data_fields

    def create_lead(self, obj_data: dict) -> Dict[str, str]:
        """Create a lead on NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.auth_service_base_url}/ussd/customer_registration/",
            method="post",
            json={"phone": obj_data.get("phone")},
            headers=self.keycloak_auth_service.get_headers(),
        )
        self.handle_response(
            caller="create_lead", response=response, success=status.HTTP_201_CREATED
        )
        print(f"CreateLead({response.json()})")
        return response.json()

    def get_customer_deposits(self, customer: dict) -> tuple:
        """Verify users account in NewGas"""
        customer_deposits, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/fetch_deposit_tokens/{customer.get('id')}",  # noqa
            method="get",
            headers=self.get_headers(
                customer_id=customer.get("id"), phone=customer.get("phone")
            ),
        )
        self.handle_response(
            caller="get_customer_deposits",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json().get("items")
        print(f"CustomerDeposit({response_data})")
        for deposit in response_data:
            data = {
                "id": deposit.get("id"),
                "token_id": deposit.get("customer_deposit_token_id"),
                "size": float(deposit.get("style_size")),
                "material": deposit.get("material_type"),
                "unit": deposit.get("measuring_unit"),
                "token_amount": deposit.get(
                    "customer_deposit_token_information", {}
                ).get("amount_of_deposit"),
                "label": f"{deposit.get('style_size')}{deposit.get('measuring_unit')} {deposit.get('material_type').capitalize()}",  # noqa
            }
            data_fields = list(data.keys())
            customer_deposits[deposit.get("material_type")].append(data)
        return self.sort_cylinder_by_size(customer_deposits), data_fields

    def get_refill_cylinders(self, customer: dict, address_id: str) -> tuple:
        """Verify users account in NewGas"""
        customer_id = customer.get("id")
        refill_cylinders, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/customer_deposit_token/{customer_id}/refill_cylinders",  # noqa
            method="get",
            headers=self.get_headers(customer_id, customer.get("phone")),
            params={"customer_address_id": address_id},
        )
        self.handle_response(
            caller="get_refill_cylinders",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json().get("items")
        print(f"GetRefillCylinders({response_data})")
        for cylinder in response_data:
            data = {
                "id": cylinder.get("id"),
                "token_id": cylinder.get("customer_deposit_token_id"),
                "size": float(cylinder.get("style_size")),
                "material": cylinder.get("material_type"),
                "unit": cylinder.get("measuring_unit"),
                "token_amount": cylinder.get(
                    "customer_deposit_token_information", {}
                ).get("amount_of_deposit"),
                "gas_cost": cylinder.get("gas_cost"),
                "label": f"{cylinder.get('style_size')}{cylinder.get('measuring_unit')} {cylinder.get('material_type').capitalize()}",  # noqa
            }
            data_fields = list(data.keys())
            refill_cylinders[cylinder.get("material_type")].append(data)
        return self.sort_cylinder_by_size(refill_cylinders), data_fields

    def get_regular_delivery(self, customer: dict) -> dict:
        """Retrieve delivery type from NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/delivery_type",
            method="get",
            params={"is_active": True, "is_deleted": False, "search": "normal"},
            headers=self.get_headers(customer.get("id"), customer.get("phone")),
        )
        self.handle_response(
            caller="get_regular_delivery", response=response, success=status.HTTP_200_OK
        )
        print(f"RegularDelivery({response.json()})")
        response_data = response.json().get("items", [])
        delivery = response_data.pop() if response_data else {}
        return {
            "id": delivery.get("id"),
            "type": delivery.get("type"),
            "cost": delivery.get("delivery_cost"),
            "description": delivery.get("description"),
            "label": f"{delivery.get('type')} Delivery",
        }

    def place_order(self, data: dict) -> dict:
        """Place user's order in NewGas system"""
        payload = {
            "customer_id": data.get("customer").get("id"),
            "customer_phone": data.get("customer").get("phone"),
            "product_data": [
                {
                    "product_style_id": data.get("cylinder").get("id"),
                    "previous_product_style_id": data.get("cylinder").get("id"),
                    "deposit_token_id": data.get("cylinder").get("token_id"),
                    "order_type": data.get("order_type"),
                    "quantity": 1,
                }
            ],
            "delivery_type_id": data.get("delivery").get("id"),
            "delivery_address_id": data.get("address").get("id"),
            "delivery_status": "created",
            "preferred_delivery_date": None,
        }
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/combined_order",
            method="post",
            headers=self.get_headers(
                data.get("customer").get("id"), data.get("customer").get("phone")
            ),
            json=payload,
        )
        self.handle_response(
            caller="place_order", response=response, success=status.HTTP_200_OK
        )
        response_data = response.json()
        print(f"PlaceOrder({response_data})")
        return {
            "id": response_data.get("transaction").get("order_id"),
            "invoice": response_data.get("transaction").get("invoice_number"),
            "payable_amount": response_data.get("transaction").get("payable_amount"),
            "cylinder_id": data.get("product_style_id"),
            "delivery_id": response_data.get("delivery").get("delivery_address_id"),
            "delivery_cost": response_data.get("delivery").get(
                "delivery_cost_to_company"
            )
            or 0,
        }

    def confirm_order(self, customer: dict, order: dict) -> dict:
        """Confirm user's order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/{order.get('id')}/confirm_order_with_receipt",  # noqa
            method="patch",
            headers=self.get_headers(customer.get("id"), customer.get("phone")),
        )
        self.handle_response(
            caller="confirm_order", response=response, success=status.HTTP_200_OK
        )
        print(f"ConfirmedOrder({response.json()})")
        response_data = response.json()
        receipt_data = response_data.get("order_receipt_details", {})
        return {
            "id": receipt_data.get("order_id"),
            "reference": receipt_data.get("order_unique_number"),
            "status": receipt_data.get("order_status"),
            "invoice_number": receipt_data.get("transaction_data", {}).get(
                "invoice_number"
            ),
            "pin": receipt_data.get("order_otp"),
        }

    def active_order(self, customer: dict, address: dict) -> dict:
        """Retrieve customer active order in NewGas system"""
        customer_id = customer.get("id")
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/customer/{customer_id}/",
            method="get",
            headers=self.get_headers(customer_id, customer.get("phone")),
            params={"address_id": address.get("id")},
        )
        self.handle_response(
            caller="active_order",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json()
        print(f"ActiveOrder({response_data})")
        return {
            "id": response_data.get("order_id"),
            "reference": response_data.get("order_unique_number"),
            "status": response_data.get("order_status"),
            "pin": response_data.get("order_otp"),
            "delivery_type": response_data.get("delivery_type"),
            "delivery_status": response_data.get("delivery_status"),
            "order_items": self.order_item_products(
                response_data.get("order_items_data")
            ),
        }

    def order_item_products(self, order_items: list) -> list:
        """Retrieve customer active order in NewGas system"""
        cylinders = defaultdict(list)
        for item in order_items:
            data = {
                "id": item.get("product_style_id"),
                "gas_cost": item.get("gas_cost")
                or item.get("cost_breakdown", {}).get("gas_cost"),
                "size": float(item.get("weight")),
                "material": item.get("material_type"),
                "unit": item.get("measuring_unit"),
                "label": f"{item.get('weight')}{item.get('measuring_unit')} {item.get('material_type').capitalize()}",  # noqa
            }
            cylinders[item.get("material_type")].append(data)
        return self.sort_cylinder_by_size(cylinders)

    def previous_refill_order(
        self, customer_id: str, phone: str, address_id: str
    ) -> dict:
        """Retrieve user's active order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/customer/{customer_id}/{address_id}/has_refill",  # noqa
            method="get",
            headers=self.get_headers(customer_id, phone),
        )
        self.handle_response(
            caller="previous_order",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        print(f"PreviousRefill({response.json()})")
        return response.json()

    def repeat_order(self, customer: dict, address: dict) -> dict:
        """Place user's order in NewGas system"""
        customer_id, address_id = customer.get("id"), address.get("id")
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/customer/{customer_id}/{address_id}/repeat_previous_order",  # noqa
            method="post",
            headers=self.get_headers(customer_id, customer.get("phone")),
            params={"source": "ussd"},
        )
        self.handle_response(
            caller="repeat_order", response=response, success=status.HTTP_200_OK
        )
        response_data = response.json()
        print(f"RepeatOrder({response_data})")
        return {
            "id": response_data.get("transaction").get("order_id"),
            "invoice": response_data.get("transaction").get("invoice_number"),
            "payable_amount": response_data.get("transaction").get("payable_amount"),
            "delivery_id": response_data.get("delivery").get("delivery_address_id"),
            "delivery_cost": response_data.get("delivery").get(
                "delivery_cost_to_company"
            )
            or 0,
            "order_items": self.order_item_products(response_data.get("order_items")),
        }

    # noinspection PyMethodMayBeStatic
    def sort_cylinder_by_size(self, cylinders: dict):
        sorted_cylinders = []
        cylinders = dict(sorted(cylinders.items(), reverse=True))
        for _, value in cylinders.items():
            sorted_cylinders.extend(sorted(value, key=itemgetter("size")))
        return sorted_cylinders

    # noinspection PyMethodMayBeStatic
    def remove_none_fields(self, data: dict):
        return {key: value for key, value in data.items() if value not in ["", None]}

    def get_headers(self, customer_id: str, phone: str) -> dict:
        token = self.keycloak_auth_service.get_access_token(
            cache_key=customer_id,
            access_func=self.get_token,
            refresh_func=self.refresh_token,
            phone=phone,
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
        params: Optional[dict] = None,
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
                json=json,
                params=self.remove_none_fields(params) if params else params,
                data=self.remove_none_fields(data) if data else data,
            )
        except exceptions.RequestException as exc:
            raise AppException.InternalServerException(
                error_message=f"NewgasError({exc})",
                error_code="EXT500",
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
        self, caller: str, response: Response, success: int, failure: list = None
    ) -> Response:
        """Check status code and raise appropriate exception"""
        failure = failure or []
        if response.status_code in failure:
            raise AppException.BadRequestException(
                error_message=f"NewGasRequestError{caller, response.status_code, response.json()}",  # noqa
                error_code=f"EXT{response.status_code}",
            )
        elif response.status_code != success:
            try:
                response_data = response.json()
            except Exception:
                response_data = response.text
            raise AppException.InternalServerException(
                error_message=f"NewGasRequestError{caller, response.status_code, response_data}",  # noqa
                error_code=f"EXT{response.status_code}",
            )
        return response
