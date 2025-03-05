import inspect
from collections import defaultdict
from datetime import datetime, timezone
from operator import itemgetter
from typing import Dict, List, Optional

import requests
from fastapi import status
from requests import Response, exceptions

from app.core.exceptions import AppException
from app.core.log import get_error_context, get_full_class_name
from app.repositories import UserRepository
from config import settings

from .keycloak_service import KeycloakAuthService
from .redis_service import RedisService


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
        print("in token ", response.text)
        self.handle_response(
            caller="get_token",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_400_BAD_REQUEST],
        )
        response_data: Dict[str, str] = response.json()
        print("newgas ussd token ", response_data)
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
        print("new gas refresh token ", response_data)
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
        print("getting customer data ", response.text)
        self.handle_response(
            caller="get_customer_data",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        print("this is the customer data ", response.json())
        return response.json()

    def get_customer_address(self, phone: str) -> tuple:
        """Retrieve users account address in NewGas"""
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
        return response.json()

    def get_newgas_cylinders(self, user_id: str, phone: str) -> tuple:
        """Retrieve NewGas branded cylinders"""
        cylinder_data, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/productstyles/productstyles_cylinders/",
            # noqa
            method="get",
            params={"is_active": True},
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="get_newgas_cylinders", response=response, success=status.HTTP_200_OK
        )
        print("this is the newgas cylinders ", response.json())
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

    def get_deposit_cylinders(self, user_id: str, phone: str) -> tuple:
        """Retrieve unbranded cylinders from NewGas system"""
        cylinder_data, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/exchangeproductstyles/exchangeproductstyles_cylinders/",  # noqa
            method="get",
            params={"is_active": True},
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="get_deposit_cylinder", response=response, success=status.HTTP_200_OK
        )
        print("this is the newgas unbranded cyliners ", response.json())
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

    def get_customer_deposits(self, user_id: str, phone: str, address_id: str) -> tuple:
        """Verify users account in NewGas"""
        customer_deposits, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/customer_deposit_token/{user_id}/refill_cylinders?customer_address_id={address_id}",  # noqa
            method="get",
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="get_customer_deposits",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json().get("items")
        print("this is customers deposits ", response_data)
        # response_data = [response_data[0]]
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

    def get_refill_cylinder(self, customer_deposit: dict, **kwargs) -> dict:
        """Retrieve NewGas branded cylinder user is qualified to refill"""
        # refill_cylinders = defaultdict(list)
        newgas_cylinders, data_fields = self.get_newgas_cylinders(**kwargs)
        dep_material = customer_deposit.get("material").lower()
        dep_size = float(customer_deposit.get("size"))
        for cylinder in newgas_cylinders:
            ng_material = cylinder.get("material").lower()
            ng_size = float(cylinder.get("size"))
            if dep_material == ng_material and dep_size == ng_size:
                return cylinder
        return {}

    def get_upgrade_cylinders(self, customer_deposits: list, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        upgrade_cylinders = defaultdict(list)
        newgas_cylinders, data_fields = self.get_newgas_cylinders(**kwargs)
        for deposit in customer_deposits:
            dep_material = deposit.get("material").lower()
            dep_size = float(deposit.get("size"))
            for cylinder in newgas_cylinders:
                ng_material = cylinder.get("material").lower()
                ng_size = float(cylinder.get("size"))
                if dep_material == ng_material and ng_size > dep_size:
                    data_fields = list(cylinder.keys())
                    if cylinder not in upgrade_cylinders.get(dep_material, []):
                        upgrade_cylinders[dep_material].append(cylinder)
        return self.sort_cylinder_by_size(upgrade_cylinders), data_fields

    # noinspection PyMethodMayBeStatic
    def sort_cylinder_by_size(self, cylinders: dict):
        sorted_cylinders = []
        cylinders = dict(sorted(cylinders.items(), reverse=True))
        for _, value in cylinders.items():
            sorted_cylinders.extend(sorted(value, key=itemgetter("size")))
        return sorted_cylinders

    def get_delivery_type(self, user_id: str, phone: str) -> tuple:
        """Retrieve delivery type from NewGas system"""
        delivery_types, data_fields = [], []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/delivery_type",
            method="get",
            params={"is_active": True, "is_deleted": False},
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="get_delivery_type", response=response, success=status.HTTP_200_OK
        )
        print("this is the delivery type ", response.json())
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

    def get_regular_delivery(self, user_id: str, phone: str) -> dict:
        """Retrieve delivery type from NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/delivery_type",
            method="get",
            params={"is_active": True, "is_deleted": False, "search": "normal"},
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="get_regular_delivery", response=response, success=status.HTTP_200_OK
        )
        print("this is the regular delivery type ", response.json())
        response_data = response.json().get("items", [])
        delivery = response_data.pop() if response_data else {}
        return {
            "id": delivery.get("id"),
            "type": delivery.get("type"),
            "cost": delivery.get("delivery_cost"),
            "description": delivery.get("description"),
            "label": f"{delivery.get('type')} Delivery",
        }

    def get_regular_delivery_time_slot(self, user_id: str, phone: str) -> dict:
        """Retrieve time slots from NewGas system"""
        hour = float(datetime.now().hour)
        response: Response = self.send_request_to_newgas(
            url=f"{settings.location_service_base_url}/timeslots",
            method="get",
            params={"is_active": True, "is_deleted": False},
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="get_regular_delivery_time_slots",
            response=response,
            success=status.HTTP_200_OK,
        )
        print("this is regular delivery ", response.json())
        time_slots = response.json().get("items", [])
        for slot in time_slots:
            start, end = slot.get("start_time"), slot.get("end_time")
            if float(start.split(":")[0]) <= hour <= float(end.split(":")[0]):
                return slot
        return {}

    def order_cost_details(
        self,
        user_id: str,
        phone: str,
        newgas_cylinder: str,
        deposit_amount: str = None,
        exchange_cylinder: str = None,
        order_type: str = "new",
    ) -> tuple:
        """Calculate user's order cost from NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/customers/cost_details_by_product_style/",
            method="get",
            headers=self.get_headers(user_id, phone),
            params=self.remove_none_fields(
                {
                    "product_style_id": newgas_cylinder,
                    "exchange_product_style_id": exchange_cylinder,
                    "deposit_token_amount": deposit_amount,
                    "order_type": order_type,
                }
            ),
        )
        self.handle_response(
            caller="order_cost_details", response=response, success=status.HTTP_200_OK
        )
        print("this is the cost for the order ", response.json())
        response_data = response.json()
        return response_data, list(response_data.keys())

    def place_order(self, data: dict) -> dict:
        """Place user's order in NewGas system"""
        print("this is the place order data ", data)
        payload = {
            "customer_id": data.get("user_id"),
            "customer_phone": data.get("phone"),
            "product_style_id": data.get("newgas_cylinder").get("id"),
            "previous_product_style_id": data.get("exchange_cylinder", {}).get("id"),
            "deposit_token_id": data.get("exchange_cylinder", {}).get("token_id"),
            "order_type": data.get("order_type"),
            "quantity": 1,
            "delivery_type_id": data.get("delivery").get("id"),
            "delivery_address_id": data.get("address").get("id"),
            "delivery_cost_to_company": data.get("delivery").get("cost"),
            "delivery_status": "created",
            "preferred_delivery_date": str(datetime.now().date()),
            "preferred_delivery_slot": data.get("time_slot", {}).get("id"),
        }
        print("this is the order payload ", payload)
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/combined_order",
            method="post",
            headers=self.get_headers(data.get("user_id"), data.get("phone")),
            json=payload,
        )
        self.handle_response(
            caller="place_order", response=response, success=status.HTTP_200_OK
        )
        response_data = response.json()
        print("ussd order response ", response_data)
        return {
            "order_id": response_data.get("transaction").get("order_id"),
            "invoice": response_data.get("transaction").get("invoice_number"),
            "payable_amount": response_data.get("transaction").get("payable_amount"),
            "cylinder_id": data.get("product_style_id"),
            "quantity": data.get("quantity"),
            "delivery_id": response_data.get("delivery").get("delivery_id"),
        }

    def get_order_details(self, user_id: str, phone: str, order_id: str) -> dict:
        """Retrieve user's order details from NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/order/{order_id}/receipt/details",
            method="get",
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="get_order_details", response=response, success=status.HTTP_200_OK
        )
        print("this is the order details ", response.json())
        response_data = response.json()
        return {
            "order_id": response_data.get("order_id"),
            "reference": response_data.get("order_unique_number"),
            "status": response_data.get("order_status"),
            "transaction_id": response_data.get("transaction_id"),
            "pin": response_data.get("order_otp"),
            "eta": response_data.get("eta"),
        }

    def confirm_order(self, user_id: str, phone: str, order_id: str) -> dict:
        """Confirm user's order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/{order_id}/confirm_order_with_receipt",
            method="patch",
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="confirm_order", response=response, success=status.HTTP_200_OK
        )
        print("this is the order confirmation ", response.json())
        response_data = response.json()
        receipt_data = response_data.get("order_receipt_details", {})
        return {
            "order_id": receipt_data.get("order_id"),
            "reference": receipt_data.get("order_unique_number"),
            "status": receipt_data.get("order_status"),
            "invoice_number": receipt_data.get("transaction_data", {}).get(
                "invoice_number"
            ),
            "pin": receipt_data.get("order_otp"),
        }

    def cancel_order(self, user_id: str, phone: str, order_id: str) -> bool:
        """Cancel user's order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/{order_id}/cancel_order",
            method="patch",
            json={
                "order_status": "cancelled_by_customer",
                "cancellation_reason_title": "Other",
                "cancellation_reason_comment": "-",
            },
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="cancel_order",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_409_CONFLICT],
        )
        print("this is the order cancellation ", response.json())
        return True

    def active_order(self, user_id: str, phone: str) -> dict:
        """Retrieve user's active order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/customer/{user_id}/",
            method="get",
            params={"source": "ussd"},
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="active_order",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json()
        print("this is the active order ", response_data)
        return {
            "order_id": response_data.get("order_id"),
            "reference": response_data.get("order_unique_number"),
            "status": response_data.get("order_status"),
            "pin": response_data.get("order_otp"),
            "delivery_type": response_data.get("delivery_type"),
            "delivery_status": response_data.get("delivery_status"),
        }

    def previous_refill_order(self, user_id: str, phone: str) -> dict:
        """Retrieve user's active order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/customer/{user_id}/",
            method="get",
            params={"source": "ussd"},
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(
            caller="active_order",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json()
        print("this is the previous order ", response_data)
        return {
            "order_id": response_data.get("order_id"),
            "reference": response_data.get("order_unique_number"),
            "status": response_data.get("order_status"),
            "pin": response_data.get("order_otp"),
            "delivery_type": response_data.get("delivery_type"),
            "delivery_status": response_data.get("delivery_status"),
        }

    def get_headers(self, user_id: str, phone: str) -> dict:
        token = self.keycloak_auth_service.get_access_token(
            cache_key=user_id,
            access_func=self.get_token,
            refresh_func=self.refresh_token,
            phone=phone,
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
                json=self.remove_none_fields(json) if json else json,
                params=self.remove_none_fields(params) if params else params,
                data=self.remove_none_fields(data) if data else data,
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
        self, caller: str, response: Response, success: int, failure: list = None
    ) -> Response:
        """Check status code and raise appropriate exception"""
        failure = failure or []
        if response.status_code in failure:
            raise AppException.BadRequestException(
                error_message=f"NewGasRequestError{caller, response.status_code, response.json()}"  # noqa
            )
        elif response.status_code != success:
            try:
                response_data = response.json()
            except Exception:
                response_data = response.text
            raise AppException.InternalServerException(
                error_message=f"NewGasRequestError{caller, response.status_code, response_data}",  # noqa
                error_code=f"NG-RS-E{response.status_code}",
            )
        return response

    def list_of_dict_to_set(self, data: List[dict]) -> set:
        return set(tuple(sorted(d.items())) for d in data)

    def set_to_list_of_dict(self, data: set) -> list:
        return [dict(d) for d in data]
