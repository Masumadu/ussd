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
from config import settings

from .redis_service import RedisService


class NewgasCrmService:
    """
    This class is an intermediary between this service and NewGas service.
    It makes API calls to the NewGas service on behalf of the user.
    """

    def __init__(self, redis_service: RedisService, user_repository: UserRepository):
        self.redis_service = redis_service
        self.user_repository = user_repository

    def create_lead(self, obj_data: dict) -> Dict[str, str]:
        """Create a lead on NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/leads",
            method="post",
            json={"phone_number": obj_data.get("phone")},
            headers=self.get_headers(),
        )
        self.handle_response(
            caller="create_lead", response=response, success=status.HTTP_200_OK
        )
        return response.json()

    def get_lead_data(self, phone: str) -> dict:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/leads/{phone}",
            method="get",
            headers=self.get_headers(),
        )
        print("getting lead data ", response.status_code, response.text)
        self.handle_response(
            caller="get_lead_data",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        print("this is the lead data ", response.json())
        return {**response.json(), "phone": phone}

    def get_customer_data(self, phone: str) -> dict:
        """Verify users account in NewGas"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/customers/details/{phone}",
            method="get",
            headers=self.get_headers(),
        )
        self.handle_response(
            caller="get_customer_data",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        print("this is the customer data ", response.json())
        return {**response.json(), "customer_phone": phone}

    def verify_account(self, phone: str):
        """Verifies user's availability in NewGas"""

        def update_or_create_user(user_id, is_verified):
            user_data = {
                "phone": phone,
                "newgas_user_id": user_id,
                "is_kyc_completed": is_verified,
                "is_verified_by_newgas": is_verified,
                "last_active": datetime.now(tz=timezone.utc),
            }
            try:
                return self.user_repository.update(
                    filter_params={"phone": phone}, obj_in=user_data
                )
            except AppException.NotFoundException:
                return self.user_repository.create(obj_in=user_data)

        try:
            customer = self.get_customer_data(phone)
            return update_or_create_user(customer.get("customer_id"), True)
        except AppException.BadRequestException:
            try:
                lead = self.get_lead_data(phone)
                return update_or_create_user(lead.get("id"), False)
            except AppException.BadRequestException:
                return None

    def get_customer_address(self, customer_addresses: list) -> tuple:
        """Retrieve users account address in NewGas"""
        addresses, data_fields = [], []
        for address in customer_addresses:
            data = {"id": address.get("id"), "label": "PlaceHolder"}
            data_fields = list(data.keys())
            addresses.append(data)
        return addresses, data_fields

    def active_order(self, phone: str) -> dict:
        """Retrieve user's active order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/sales/{phone}",
            method="get",
            headers=self.get_headers(),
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
            "order_id": response_data.get("id"),
            "reference": response_data.get("number"),
            "status": response_data.get("status"),
            "product": response_data.get("product_ids"),
        }

    def previous_refill_order(self, phone: str) -> dict:
        """Retrieve user's active order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/sales/previous/{phone}",
            method="get",
            headers=self.get_headers(),
        )
        self.handle_response(
            caller="previous_order",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json()
        print("this is the previous order ", response_data)
        return {
            "order_id": response_data.get("id"),
            "reference": response_data.get("number"),
            "status": response_data.get("status"),
            "product": response_data.get("product_ids"),
        }

    def get_newgas_cylinders(self) -> tuple:
        """Retrieve NewGas branded cylinders"""
        cylinder_data, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/products",
            method="get",
            headers=self.get_headers(),
        )
        self.handle_response(
            caller="get_newgas_cylinders", response=response, success=status.HTTP_200_OK
        )
        print("this is the newgas cylinders ", response.json())
        for value in response.json():
            material = str(value.get("product_type")).lower()
            size = float(value.get("product_size"))
            data = {
                "id": value.get("id"),
                "size": size,
                "material": material,
                "unit": "kg",
                "label": f"{size}kg {material.capitalize()}",
            }
            data_fields = list(data.keys())
            cylinder_data[material].append(data)
        return self.sort_cylinder_by_size(cylinder_data), data_fields

    def get_customer_deposits(self, phone: str) -> tuple:
        """Verify users account in NewGas"""
        customer_deposits, data_fields = defaultdict(list), []
        customer_data = self.get_customer_data(phone)
        deposits = customer_data.get("deposits", [])
        print("this is customers deposits ", deposits)
        for deposit in deposits:
            if str(deposit.get("product_type", "")).lower() in ["steel", "composite"]:
                equivalent = max(
                    self.get_equivalent_product(deposit.get("deposit_id")),
                    key=lambda x: x["product_size"],
                    default={"product_size": 0, "product_type": ""},
                )
                data = {
                    "id": deposit.get("deposit_id"),
                    "size": float(equivalent.get("product_size")),
                    "material": str(equivalent.get("product_type")).lower(),
                    "unit": "kg",
                    "label": f"{equivalent.get('product_size')}kg {equivalent.get('product_type').capitalize()}",  # noqa
                }
                data_fields = list(data.keys())
                customer_deposits[deposit.get("product_type")].append(data)
        return self.sort_cylinder_by_size(customer_deposits), data_fields

    def get_product_details(self, product_ids: list) -> list:
        """Calculate user's order cost from NewGas system"""
        result = []
        for product_id in product_ids:
            response: Response = self.send_request_to_newgas(
                url=f"{settings.newgas_crm_base_url}/products/{product_id}",
                method="get",
                headers=self.get_headers(),
            )
            self.handle_response(
                caller="order_cost_details",
                response=response,
                success=status.HTTP_200_OK,
            )
            print("this is the cost for the order ", response.json())
            response_data = response.json()
            data = {
                "id": response_data.get("id"),
                "size": float(response_data.get("product_size")),
                "material": str(response_data.get("product_type")),
                "unit": "kg",
                "label": f"{response_data.get('product_size')}kg {response_data.get('product_type').capitalize()}",  # noqa
                "gas_cost": float(response_data.get("cost")),
            }
            result.append(data)
        return result

    def get_equivalent_product(self, deposit_id: str) -> list:
        """Retrieve unbranded cylinders from NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/products/deposits/equivalent-product",
            method="get",
            params={"deposit_id": deposit_id},
            headers=self.get_headers(),
        )
        self.handle_response(
            caller="get_refill", response=response, success=status.HTTP_200_OK
        )
        print("this is the newgas equivalent cylinders ", response.json())
        return response.json()

    def get_refill_cylinder(self, customer_deposit: dict) -> dict:
        """Retrieve NewGas branded cylinder user is qualified to refill"""
        newgas_cylinders, data_fields = self.get_newgas_cylinders()
        dep_material = customer_deposit.get("material")
        dep_size = customer_deposit.get("size")
        for cylinder in newgas_cylinders:
            ng_material = cylinder.get("material")
            ng_size = cylinder.get("size")
            if dep_material == ng_material and dep_size == ng_size:
                return cylinder
        raise AppException.BadRequestException(
            error_message="refill cylinder not found for deposit"
        )

    # noinspection PyMethodMayBeStatic
    def sort_cylinder_by_size(self, cylinders: dict):
        sorted_cylinders = []
        cylinders = dict(sorted(cylinders.items(), reverse=True))
        for _, value in cylinders.items():
            sorted_cylinders.extend(sorted(value, key=itemgetter("size")))
        return sorted_cylinders

    def place_previous_refill(self, customer_id: str) -> dict:
        """Place user's order in NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/sales/refill",
            method="post",
            headers=self.get_headers(),
            json={"customer_id": customer_id},
        )
        self.handle_response(
            caller="place_previous_order", response=response, success=status.HTTP_200_OK
        )
        response_data = response.json()
        print("ussd order response ", response_data)
        return {
            "order_id": response_data.get("id"),
            "reference": response_data.get("number"),
            "status": response_data.get("status"),
        }

    def place_new_refill(self, data: dict) -> dict:
        """Place user's order in NewGas system"""
        payload = {
            "customer_id": data.get("user").get("customer_id"),
            "product_ids": [
                product.get("id") for product in data.get("newgas_cylinder")
            ],
            "address_id": data.get("address").get("id"),
        }
        print("this is the order payload ", payload)
        response: Response = self.send_request_to_newgas(
            url=f"{settings.newgas_crm_base_url}/sales/create",
            method="post",
            headers=self.get_headers(),
            json=payload,
        )
        self.handle_response(
            caller="place_new_order", response=response, success=status.HTTP_200_OK
        )
        response_data = response.json()
        print("ussd order response ", response_data)
        return {
            "order_id": response_data.get("id"),
            "reference": response_data.get("number"),
            "status": response_data.get("status"),
        }

    # noinspection PyMethodMayBeStatic
    def remove_none_fields(self, data: dict):
        return {key: value for key, value in data.items() if value not in ["", None]}

    # noinspection PyMethodMayBeStatic
    def get_headers(self) -> dict:
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "API-KEY": settings.newgas_crm_apikey,
        }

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
                error_code="NGE500",
                context=get_error_context(
                    exc_class=get_full_class_name(exc),
                    module=__name__,
                    method=inspect.currentframe().f_code.co_name,
                    calling_module=str(inspect.stack()[1]),
                    calling_method=inspect.currentframe().f_back.f_code.co_name,
                    error=str(exc),
                ),
            )

    # noinspection PyMethodMayBeStatic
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
                error_code=f"NGE{response.status_code}",
            )
        return response
