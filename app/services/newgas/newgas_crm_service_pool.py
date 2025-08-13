import inspect
from collections import defaultdict
from datetime import datetime, timezone
from operator import itemgetter
from typing import Dict, List, Optional, Union

import httpx
from fastapi import status
from httpx import HTTPError, Response
from loguru import logger as loguru_logger

from app import constants
from app.core.exceptions import AppException
from app.core.log import get_error_context, get_full_class_name
from app.repositories import UserRepository
from app.services.redis_service import RedisService
from config import settings

from ..async_http_service import AsyncHttpClientService


class NewgasService:
    """
    This class is an intermediary between this service and NewGas service.
    It makes API calls to the NewGas service on behalf of the user.
    """

    def __init__(
        self,
        redis_service: RedisService,
        user_repository: UserRepository,
        async_http_client_service: AsyncHttpClientService,
    ):
        self.redis_service = redis_service
        self.user_repository = user_repository
        self.http_service = async_http_client_service

    async def update_or_create_user(self, phone, user_id, is_verified):
        user_data = {
            "phone": phone,
            "newgas_user_id": str(user_id),
            "is_kyc_completed": is_verified,
            "is_verified_by_newgas": is_verified,
            "last_active": datetime.now(tz=timezone.utc),
        }
        try:
            return await self.user_repository.update(
                filter_params={"phone": phone}, obj_in=user_data
            )
        except AppException.NotFoundException:
            return await self.user_repository.create(obj_in=user_data)

    async def create_lead(self, obj_data: dict) -> Dict[str, str]:
        """Create a lead on NewGas system"""
        phone = obj_data.get("phone")
        response: Response = await self.send_request(
            http_client=await self.http_service.get_crm_client(),
            url="leads",
            method="post",
            json={"phone_number": phone},
            headers=self.get_headers(),
        )
        self.handle_response(
            caller=f"create_lead{phone,}", response=response, success=status.HTTP_200_OK
        )
        return response.json()

    async def get_lead_data(self, phone: str) -> dict:
        """Verify users account in NewGas"""
        response: Response = await self.send_request(
            http_client=await self.http_service.get_crm_client(),
            url=f"leads/{phone}",
            method="get",
            headers=self.get_headers(),
        )
        self.handle_response(
            caller=f"get_lead_data{phone,}",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        loguru_logger.info(f"Lead{response.status_code, response.json()}")
        return {**response.json(), "phone": phone, "is_verified": False}

    async def get_customer_data(self, phone: str) -> dict:
        """Verify users account in NewGas"""
        response: Response = await self.send_request(
            http_client=await self.http_service.get_crm_client(),
            url=f"customers/details/{phone}",
            method="get",
            headers=self.get_headers(),
        )
        self.handle_response(
            caller=f"get_customer_data{phone,}",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json()
        loguru_logger.info(f"Customer{response.status_code, response_data}")
        response_data["deposits"] = self.unique_deposits(
            deposits=response_data.get("deposits")
        )
        return {"customer_phone": phone, **response_data, "is_verified": True}

    async def verify_account(self, phone: str):
        """Verifies user's availability in NewGas"""
        try:
            customer = await self.get_customer_data(phone)
            result = await self.update_or_create_user(
                phone=phone, user_id=customer.get("customer_id"), is_verified=True
            )
            customer["user_id"] = str(result.id)
            return customer
        except AppException.BadRequestException:
            try:
                lead = await self.get_lead_data(phone)
                result = await self.update_or_create_user(
                    phone=phone, user_id=lead.get("id"), is_verified=False
                )
                lead["user_id"] = str(result.id)
                return lead
            except AppException.BadRequestException:
                return None

    async def get_customer_address(self, customer_addresses: list) -> tuple:
        """Retrieve users account address in NewGas"""
        addresses, data_fields = [], []
        for address in customer_addresses:
            digital_address = self._is_set(address.get("digital_address")).upper()
            area = self._is_set(address.get("area")).title()
            data = {
                "id": address.get("id"),
                "address_code": digital_address,
                "label": f"{digital_address}({area})" if area else digital_address,
            }
            data_fields = list(data.keys())
            addresses.append(data)
        loguru_logger.info(f"Address({addresses})")
        return addresses, data_fields

    # noinspection PyMethodMayBeStatic
    def unique_deposits(self, deposits: List[dict]):
        processed, unique_deposits, deposits = set(), [], deposits or []
        for deposit in deposits:
            key = (deposit.get("product_type"), deposit.get("product_size"))
            if key not in processed:
                processed.add(key)
                unique_deposits.append(deposit)
        return unique_deposits

    async def active_order(self, phone: str) -> dict:
        """Retrieve user's active order in NewGas system"""
        response: Response = await self.send_request(
            http_client=await self.http_service.get_crm_client(),
            url=f"sales/{phone}",
            method="get",
            headers=self.get_headers(),
        )
        self.handle_response(
            caller=f"active_order{phone,}",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json()
        loguru_logger.info(f"ActiveOrder{response.status_code, response_data}")
        return {
            "order_id": response_data.get("id"),
            "reference": response_data.get("number"),
            "status": response_data.get("status"),
            "product": response_data.get("product_ids"),
            "address_id": response_data.get("delivery_address").get("id"),
        }

    async def previous_refill_order(self, phone: str) -> dict:
        """Retrieve user's active order in NewGas system"""
        response: Response = await self.send_request(
            http_client=await self.http_service.get_crm_client(),
            url=f"sales/previous/{phone}",
            method="get",
            headers=self.get_headers(),
        )
        self.handle_response(
            caller=f"previous_order{phone,}",
            response=response,
            success=status.HTTP_200_OK,
            failure=[status.HTTP_404_NOT_FOUND],
        )
        response_data = response.json()
        loguru_logger.info(f"PreviousOrder{response.status_code, response_data}")
        return {
            "order_id": response_data.get("id"),
            "reference": response_data.get("number"),
            "status": response_data.get("status"),
            "product": response_data.get("product_ids"),
        }

    async def get_newgas_cylinders(self) -> tuple:
        """Retrieve NewGas branded cylinders"""
        cylinder_data, data_fields = defaultdict(list), []
        response: Response = await self.send_request(
            http_client=await self.http_service.get_crm_client(),
            url="products",
            method="get",
            headers=self.get_headers(),
        )
        self.handle_response(
            caller="get_newgas_cylinders", response=response, success=status.HTTP_200_OK
        )
        loguru_logger.info(f"NewGasProduct{response.status_code, response.json()}")
        for value in response.json():
            material = str(value.get("product_type")).lower()
            size = float(value.get("product_size"))
            if material in constants.PRODUCT_TYPES:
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

    async def get_customer_deposits(self, customer_data: dict) -> tuple:
        """Verify users account in NewGas"""
        customer_deposits, data_fields = defaultdict(list), []
        deposits = customer_data.get("deposits", [])
        loguru_logger.info(f"Deposits({deposits})")
        for deposit in deposits:
            if str(deposit.get("product_type", "")).lower() in constants.PRODUCT_TYPES:
                equivalent = max(
                    await self.get_equivalent_product(deposit.get("deposit_id")),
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
                customer_deposits[data.get("material")].append(data)
        return self.sort_cylinder_by_size(customer_deposits), data_fields

    async def get_product_details(self, product_ids: list) -> list:
        """Calculate user's order cost from NewGas system"""
        result = []
        for product_id in product_ids:
            response: Response = await self.send_request(
                http_client=await self.http_service.get_crm_client(),
                url=f"products/{product_id}",
                method="get",
                headers=self.get_headers(),
            )
            try:
                self.handle_response(
                    caller=f"product_details{product_id,}",
                    response=response,
                    success=status.HTTP_200_OK,
                    failure=[status.HTTP_404_NOT_FOUND],
                )
                response_data = response.json()
                size = response_data.get("product_size") or 0
                data = {
                    "id": response_data.get("id"),
                    "size": float(size),
                    "material": str(response_data.get("product_type")),
                    "unit": "kg",
                    "label": f"{size}kg {response_data.get('product_type').capitalize()}",
                    # noqa
                    "gas_cost": float(response_data.get("price") or 0),
                }
                result.append(data)
            except AppException.BadRequestException:
                continue
        loguru_logger.info(f"ProductDetail({result})")
        return result

    async def get_equivalent_product(self, deposit_id: str) -> list:
        """Retrieve unbranded cylinders from NewGas system"""
        response: Response = await self.send_request(
            http_client=await self.http_service.get_crm_client(),
            url="products/deposits/equivalent-product",
            method="get",
            params={"deposit_id": deposit_id},
            headers=self.get_headers(),
        )
        self.handle_response(
            caller=f"get_equivalent_product{deposit_id,}",
            response=response,
            success=status.HTTP_200_OK,
        )
        loguru_logger.info(f"EquivalentProduct{response.status_code, response.json()}")
        return response.json()

    async def get_refill_cylinder(self, customer_deposit: dict) -> dict:
        """Retrieve NewGas branded cylinder user is qualified to refill"""
        newgas_cylinders, data_fields = await self.get_newgas_cylinders()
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

    async def place_order(self, data: dict) -> dict:
        """Place user's order in NewGas system"""
        payload = {
            "customer_id": data.get("customer").get("customer_id"),
            "product_ids": [
                product.get("id") for product in data.get("newgas_cylinder")
            ],
            "address_id": data.get("address").get("id"),
        }
        loguru_logger.info(f"OrderPayload({payload})")
        response: Response = await self.send_request(
            http_client=await self.http_service.get_crm_client(),
            url="sales/create",
            method="post",
            headers=self.get_headers(),
            json=payload,
        )
        self.handle_response(
            caller=f"place_new_order{data,}",
            response=response,
            success=status.HTTP_200_OK,
        )
        response_data = response.json()
        loguru_logger.info(f"Order{response.status_code, response_data}")
        return {
            "order_id": response_data.get("id"),
            "reference": response_data.get("number"),
            "status": response_data.get("status"),
        }

    async def outstanding_orders(self, phone: str) -> list:
        """Place user's order in NewGas system"""
        # response: Response = await self.send_request(
        #     http_client=await self.http_service.get_crm_client(),
        #     url=f"sales/quotations/{phone}",
        #     method="get",
        #     headers=self.get_headers(),
        # )
        # self.handle_response(
        #     caller=f"outstanding_order({phone})",
        #     response=response,
        #     success=status.HTTP_200_OK,
        # )
        # response_data = response.json()
        response_data = [
            {
                "number": "S57466",
                "status": "draft",
                "id": 57466,
                "amount": 700,
                "products": [
                    {
                        "id": 4,
                        "name": "Bottled LPG 50kg [Steel]",
                        "type": "Steel",
                        "size": 50,
                    }
                ],
            }
        ]
        # loguru_logger.info(f"OutstandingOrder{response.status_code, response_data}")
        return response_data

    def get_outstanding_orders(self, data: list) -> tuple:
        """Verify users account in NewGas"""
        result, data_fields = [], []
        # data.append({
        #     "number": "S57466",
        #     "status": "draft",
        #     "id": 57466,
        #     "amount": 700,
        #     "products": [
        #         {
        #             "id": 4,
        #             "name": "Bottled LPG 50kg [Steel]",
        #             "type": "Steel",
        #             "size": 50
        #         },
        #         {
        #             "id": 6,
        #             "name": "Bottled LPG 50kg [Steel]",
        #             "type": "Steel",
        #             "size": 20
        #         },
        #         {
        #             "id": 8,
        #             "name": "Bottled LPG 50kg [Steel]",
        #             "type": "Steel",
        #             "size": "qwerqeqrqrqrlqjldjfljdsflakjdflakf"
        #         }
        #     ]
        # })
        for order in data:
            products = order.get("products")
            desc = ",".join(f"{p.get('size')}kg {p.get('type')}" for p in products)
            data = {
                "id": order.get("id"),
                "reference": order.get("number"),
                "amount": order.get("amount"),
                "products": order.get("products"),
                "label": f"#{order.get('number')} ({desc})",
            }
            data_fields = list(data.keys())
            result.append(data)
        return result, data_fields

    async def make_payment(self, order_number: str, phone: str) -> dict:
        """Place user's order in NewGas system"""
        payload = {"order_id": order_number, "number": phone}
        loguru_logger.info(f"MakePaymentPayload({payload})")
        # response: Response = await self.send_request(
        #     http_client=await self.http_service.get_crm_client(),
        #     url="sales/create",
        #     method="post",
        #     headers=self.get_headers(),
        #     json=payload,
        # )
        # self.handle_response(
        #     caller=f"make_payment({payload})",
        #     response=response,
        #     success=status.HTTP_200_OK,
        # )
        # response_data = response.json()
        # loguru_logger.info(f"Order{response.status_code, response_data}")
        # return {
        #     "order_id": response_data.get("id"),
        #     "reference": response_data.get("number"),
        #     "status": response_data.get("status"),
        # }
        return {}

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
    async def send_request(
        self,
        http_client: httpx.AsyncClient,
        method: str,
        url: str,
        headers: Optional[dict] = None,
        json: Optional[dict] = None,
        data: Optional[dict] = None,
        params: Optional[dict] = None,
    ) -> Response:
        http_request = http_client.build_request(
            url=url,
            method=method,
            headers=headers,
            json=self.remove_none_fields(json) if json else json,
            params=self.remove_none_fields(params) if params else params,
            data=self.remove_none_fields(data) if data else data,
        )
        try:
            return await http_client.send(http_request)
        except HTTPError as exc:
            raise AppException.InternalServerException(
                error_message=f"NewgasError({http_request.url}, {exc})",
                error_code="EXT500",
                context=get_error_context(
                    exc_class=get_full_class_name(exc),
                    module=__name__,
                    method=inspect.currentframe().f_code.co_name,
                    calling_module=str(inspect.stack()[1]),
                    calling_method=inspect.currentframe().f_back.f_code.co_name,
                    error=f"{http_request.url, exc}",
                ),
            )

    # noinspection PyMethodMayBeStatic
    def handle_response(
        self, caller: str, response: Response, success: int, failure: list = None
    ) -> Response:
        """Check status code and raise appropriate exception"""
        failure = failure or []
        response_data = self.response_data(response)
        if response.status_code in failure:
            raise AppException.BadRequestException(
                error_message=f"NewGasRequestError - caller: {caller}, status: {response.status_code}, data: {response_data}",  # noqa
                error_code=f"EXT{response.status_code}",
            )
        elif response.status_code != success:
            raise AppException.InternalServerException(
                error_message=f"NewGasRequestError - caller: {caller}, status: {response.status_code}, data: {response_data}",  # noqa
                error_code=f"EXT{response.status_code}",
            )
        return response

    # noinspection PyMethodMayBeStatic
    def response_data(self, response: Response) -> Union[dict, str]:
        """Check status code and raise appropriate exception"""
        try:
            return response.json()
        except Exception:  # noqa
            return response.content.decode("utf-8", errors="ignore")

    # noinspection PyMethodMayBeStatic
    def _is_set(self, value):
        if value is False:
            return ""
        return f"{value}"
