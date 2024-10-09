import inspect
from collections import defaultdict
from datetime import datetime
from operator import itemgetter
from pprint import pprint
from typing import Dict, List, Optional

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
        """Get user access token from NewGas"""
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
        """Refresh the user's access token"""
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

    def get_newgas_cylinders(self, user_id: str, phone: str) -> tuple:
        """Retrieve NewGas branded cylinders"""
        cylinder_data, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/productstyles/productstyles_cylinders/",  # noqa
            method="get",
            params={"is_active": True},
            headers=self.get_headers(user_id, phone),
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

    def get_deposit_cylinders(self, user_id: str, phone: str) -> tuple:
        """Retrieve unbranded cylinders from NewGas system"""
        cylinder_data, data_fields = defaultdict(list), []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/exchangeproductstyles/exchangeproductstyles_cylinders/",  # noqa
            method="get",
            params={"is_active": True},
            headers=self.get_headers(user_id, phone),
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

    def get_customer_deposits(self, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        customer_deposits, data_fields = defaultdict(list), []
        # response: Response = self.send_request_to_newgas(
        #     url=f"{settings.product_service_base_url}/customer_deposit_token/{kwargs.get('user_id')}/refill_cylinders?customer_address_id={kwargs.get('address_id')}", # noqa
        #     method="get",
        #     headers=self.get_headers(kwargs),
        # )
        # self.handle_response(
        #     response=response,
        #     success=status.HTTP_200_OK,
        #     failure=[status.HTTP_404_NOT_FOUND],
        # )
        # raise AppException.BadRequestException("ewlrq")
        response_data = [
            # {
            #     "customer_deposit_token_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
            #     "id": "6777ab20-dbea-4177-b169-30b669bc62b0",
            #     "style_description": "string",
            #     "style_size": "3",
            #     "material_type": "composite",
            #     "measuring_unit": "kg",
            #     "gas_cost": 45.66,
            #     "deposit": 15,
            # },
            {
                "customer_deposit_token_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                "id": "a60e20db-1c94-4825-9c8b-822d2a4008ed",
                "style_description": "string",
                "style_size": "6",
                "material_type": "steel",
                "measuring_unit": "kg",
                "gas_cost": 34.66,
                "deposit": 30,
            },
            {
                "customer_deposit_token_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                "id": "963d6b1f-9ae5-43c9-8fe0-0d283f91211a",
                "style_description": "string",
                "style_size": "3",
                "material_type": "steel",
                "measuring_unit": "kg",
                "gas_cost": 34.66,
                "deposit": 30,
            },
        ]
        for deposit in response_data:
            size = int(deposit.get("style_size"))
            material = deposit.get("material_type").capitalize()
            unit = deposit.get("measuring_unit")
            data = {
                "id": deposit.get("id"),
                "size": size,
                "material": material,
                "unit": unit,
                "gas_cost": deposit.get("gas_cost"),
                "deposit_cost": deposit.get("deposit"),
                "label": f"{size}{unit} {material}",
            }
            data_fields = list(data.keys())
            customer_deposits[material].append(data)
        return self.sort_cylinder_by_size(customer_deposits), data_fields

    def get_refill_cylinders(self, customer_deposits: list, **kwargs) -> tuple:
        """Retrieve NewGas branded cylinder user is qualified to refill"""
        refill_cylinders = defaultdict(list)
        newgas_cylinders, data_fields = self.get_newgas_cylinders(**kwargs)
        for deposit in customer_deposits:
            dep_material = deposit.get("material").lower()
            dep_size = int(deposit.get("size"))
            for cylinder in newgas_cylinders:
                ng_material = cylinder.get("material").lower()
                ng_size = int(cylinder.get("size"))
                if dep_material == ng_material and dep_size >= ng_size:
                    cylinder["gas_cost"] = deposit.get("gas_cost")
                    data_fields = list(cylinder.keys())
                    if cylinder not in refill_cylinders.get(dep_material, []):
                        refill_cylinders[dep_material].append(cylinder)
        pprint(refill_cylinders)
        return self.sort_cylinder_by_size(refill_cylinders), data_fields

    def get_upgrade_cylinders(self, customer_deposits: list, **kwargs) -> tuple:
        """Verify users account in NewGas"""
        upgrade_cylinders = defaultdict(list)
        newgas_cylinders, data_fields = self.get_newgas_cylinders(**kwargs)
        for deposit in customer_deposits:
            dep_material = deposit.get("material").lower()
            dep_size = int(deposit.get("size"))
            for cylinder in newgas_cylinders:
                ng_material = cylinder.get("material").lower()
                ng_size = int(cylinder.get("size"))
                if dep_material == ng_material and ng_size > dep_size:
                    cylinder["gas_cost"] = deposit.get("gas_cost")
                    cylinder["deposit_cost"] = deposit.get("deposit_cost")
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

    def get_regular_delivery_time_slots(self, user_id: str, phone: str) -> tuple:
        """Retrieve time slots from NewGas system"""
        time_slots, data_fields = [], []
        response: Response = self.send_request_to_newgas(
            url=f"{settings.location_service_base_url}/timeslots",
            method="get",
            params={"is_active": True, "is_deleted": False},
            headers=self.get_headers(user_id, phone),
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

    def order_cost_details(
        self,
        newgas_cylinder: str,
        user_id: str,
        phone: str,
        exchange_cylinder: str = None,
        order_type: str = "new",
    ) -> tuple:
        """Calculate user's order cost from NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.product_service_base_url}/customers/cost_details_by_product_style/",
            method="get",
            headers=self.get_headers(user_id, phone),
            params={
                "product_style_id": newgas_cylinder,
                "exchange_product_style_id": exchange_cylinder,
                "order_type": order_type,
            },
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        response_data = response.json()
        return response_data, list(response_data.keys())

    def place_order(self, user_id: str, phone: str, data: dict) -> dict:
        """Place user's order in NewGas system"""
        data = {
            "customer_id": user_id,
            "customer_phone": phone,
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
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/ussd/combined_order",
            method="post",
            headers=self.get_headers(user_id, phone),
            json=data,
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        response_data = response.json()
        return {
            "order_id": response_data.get("transaction").get("order_id"),
            "invoice": response_data.get("transaction").get("invoice_number"),
            "payable_amount": response_data.get("transaction").get("payable_amount"),
            "cylinder_id": response_data.get("cart").get("product_style_id"),
            "quantity": response_data.get("cart").get("quantity"),
            "delivery_id": response_data.get("delivery").get("delivery_id"),
        }

    def get_order_details(self, user_id: str, phone: str, order_id: str) -> dict:
        """Retrieve user's order details from NewGas system"""
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/order/{order_id}/receipt/details",
            method="get",
            headers=self.get_headers(user_id, phone),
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

    def confirm_order(self, user_id: str, phone: str, order_id: str) -> dict:
        """Confirm user's order in NewGas system"""
        print("this is the order id ", order_id)
        response: Response = self.send_request_to_newgas(
            url=f"{settings.order_service_base_url}/{order_id}/confirm_order_with_receipt",
            method="patch",
            headers=self.get_headers(user_id, phone),
        )
        self.handle_response(response=response, success=status.HTTP_200_OK)
        response_data = response.json()
        receipt_data = response_data.get("order_receipt_details", {})
        # res = {
        #     "confirm_order": {
        #         "cancellation_reason_title": null,
        #         "cancellation_reason_comment": null,
        #         "is_active": null,
        #         "is_deleted": false,
        #         "ng_id": null,
        #         "invoice_url": null,
        #         "cart_type": "product",
        #         "deleted_by": null,
        #         "id": "4f8f8018-ae55-4534-93f3-c10c97637586",
        #         "order_type": null,
        #         "deleted_at": null,
        #         "cancelled_by": null,
        #         "updated_by": null,
        #         "order_status": "confirmed",
        #         "order_unique_number": "101905",
        #         "updated_at": "2024-10-09T08:40:44.381671+00:00",
        #         "created_by": null,
        #         "customer_id": "cec411ea-e84c-49ac-b6a6-efb32dcba398",
        #         "created_at": "2024-10-09T08:40:43.996922+00:00"
        #     },
        #     "order_receipt_details": {
        #         "phone": "+233246687540",
        #         "first_name": "CHRISTIANK",
        #         "last_name": "SOWADA",
        #         "address": {
        #             "id": "81d5f8c0-7ca6-479d-9346-750eaf01d0b4",
        #             "address_code": "GA4541507",
        #             "longitude": "-0.178966752935517",
        #             "latitude": "5.64751342331471",
        #             "region": "Greater Accra",
        #             "district": "Ayawaso West",
        #             "area": "UNIVERSITY OF GHANA-LEGON",
        #             "street": "J.J. Rawlings Avenue",
        #             "post_code": "GA454",
        #             "is_active": true,
        #             "source": null,
        #             "created_by": null,
        #             "deleted_by": null,
        #             "updated_by": null,
        #             "created_at": "2024-01-30T10:09:39.285436+00:00",
        #             "updated_at": "2024-01-30T10:09:39.285436+00:00",
        #             "deleted_at": null,
        #             "is_deleted": false
        #         },
        #         "from": "Greater Accra",
        #         "seller_name": "Newgas",
        #         "seller_address": "House No. 8, 2nd Rangoon Close Cantonments, Accra",
        #         "seller_phone": "+233 302 567 888",
        #         "order_status": "confirmed",
        #         "order_created_date": "2024-10-09",
        #         "order_created_time": "08:40 AM",
        #         "order_id": "4f8f8018-ae55-4534-93f3-c10c97637586",
        #         "order_unique_number": "101905",
        #         "transaction_id": null,
        #         "order_items_data": [
        #             {
        #                 "style_name": "3KG cylinder",
        #                 "quantity": 1,
        #                 "deposit": 50,
        #                 "gas_cost": 28.5,
        #                 "total_cost": 78.5,
        #                 "order_type": "ab585c89-524b-4173-914e-122dc5cd1eff",
        #                 "material_type": "Steel"
        #             }
        #         ],
        #         "delivery_charge": 0,
        #         "total_payable_amount": 78.5,
        #         "invoice_number": "INV-1874",
        #         "transaction_data": {
        #             "payable_amount": 78.5,
        #             "is_active": true,
        #             "order_id": "4f8f8018-ae55-4534-93f3-c10c97637586",
        #             "paid_amount": 0,
        #             "deleted_at": null,
        #             "id": "290125fc-78c0-4126-a88d-fa28d2846353",
        #             "refund_breakdown": null,
        #             "is_deleted": false,
        #             "invoice_number": "INV-1874",
        #             "refund_amount": 0,
        #             "created_by": null,
        #             "transaction_id": null,
        #             "refund_destination": null,
        #             "updated_by": null,
        #             "transaction_meta": null,
        #             "created_at": "2024-10-09T08:40:43.996922+00:00",
        #             "deleted_by": null,
        #             "transaction_type": "cash_on_delivery",
        #             "updated_at": "2024-10-09T08:40:43.996922+00:00",
        #             "payment_status": "pending",
        #             "failure_reason": null
        #         },
        #         "order_otp": "6690"
        #     }
        # }
        return {
            "order_id": receipt_data.get("order_id"),
            "reference": receipt_data.get("order_unique_number"),
            "status": receipt_data.get("order_status"),
            "transaction_id": receipt_data.get("transaction_id"),
            "pin": receipt_data.get("order_otp"),
            "eta": response_data.get("eta"),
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
        self.handle_response(response=response, success=status.HTTP_200_OK)
        return True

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
        self, response: Response, success: int, failure: list = None
    ) -> Response:
        """Check status code and raise appropriate exception"""
        failure = failure or []
        if response.status_code in failure:
            raise AppException.BadRequestException(
                error_message=f"NewGasRequestError{response.status_code, response.json()}"
            )
        elif response.status_code != success:
            try:
                response_data = response.json()
            except Exception:
                response_data = response.text
            raise AppException.InternalServerException(
                error_message=f"NewGasRequestError{response.status_code, response_data}",
                error_code=f"NG-RS-E{response.status_code}",
            )
        return response

    def list_of_dict_to_set(self, data: List[dict]) -> set:
        return set(tuple(sorted(d.items())) for d in data)

    def set_to_list_of_dict(self, data: set) -> list:
        return [dict(d) for d in data]
