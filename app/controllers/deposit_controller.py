from decimal import Decimal

from app.core.exceptions import AppException
from app.services import NewgasService, RedisService

from .order_controller import OrderController


class DepositController:
    """Serves the menu for deposit flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        order_controller: OrderController,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.order_controller = order_controller

    # noinspection PyMethodMayBeStatic
    def home(self):
        """Serves the home menu"""
        header = "Select your preferred deposit"
        options = ["Cash Deposit", "Cylinder Deposit"]
        return header, options

    def cash_cylinders(self, user_id: str, phone: str):
        """Serves the menu for cash deposit"""
        header = "Cash Deposit is the monetary value paid for the cylinder. Select your preferred cylinder size"  # noqa
        (
            newgas_cylinders,
            data_fields,
        ) = self.newgas_service.get_newgas_cylinders(user_id=user_id, phone=phone)
        return header, newgas_cylinders, data_fields

    def cash_cylinder_cost_details(
        self, user_id: str, phone: str, newgas_cylinder: dict
    ):
        """Handles ussd calls to NewGas for cash deposit pricing"""
        cost_details, _ = self.newgas_service.order_cost_details(
            user_id=user_id, phone=phone, newgas_cylinder=newgas_cylinder.get("id")
        )
        return {**newgas_cylinder, **cost_details}

    def exchange_cylinders(self, user_id: str, phone: str):
        """Serves the menu for cylinder deposit"""
        header = "Select your preferred cylinder size to use as deposit"
        (
            newgas_cylinders,
            data_fields,
        ) = self.newgas_service.get_deposit_cylinders(user_id=user_id, phone=phone)
        return header, newgas_cylinders, data_fields

    def exchange_cylinder_cost_details(
        self, user_id: str, phone: str, newgas_cylinder: dict, exchange_cylinder: dict
    ):
        """Handles ussd calls to NewGas for cylinder deposit pricing"""
        cost_details, _ = self.newgas_service.order_cost_details(
            user_id=user_id,
            phone=phone,
            newgas_cylinder=newgas_cylinder.get("id"),
            exchange_cylinder=exchange_cylinder.get("id"),
            order_type="exchange",
        )
        return {**newgas_cylinder, **cost_details}

    def deposit_cylinders(self, user_id: str, phone: str, address_id):
        """Handles ussd calls to NewGas for customer deposits"""
        try:
            return self.newgas_service.get_customer_deposits(
                user_id=user_id, phone=phone, address_id=address_id
            )
        except AppException.BadRequestException:
            return [], []

    # noinspection PyMethodMayBeStatic
    def cash_summary(self, newgas_cylinder: dict, delivery: dict):
        """Serves the menu for cash deposit summary"""
        dep_cost = Decimal(newgas_cylinder.get("deposit_cost"))
        payable_amount = Decimal(newgas_cylinder.get("payable_amount"))
        gas_cost = Decimal(newgas_cylinder.get("gas_cost"))
        delivery_cost = Decimal(delivery.get("cost"))
        header = [
            f"Deposit Cylinder: {newgas_cylinder.get('label')} | GHS {dep_cost}",
            f"Gas Cost: GHS {gas_cost}",
            f"Delivery Charge: GHS {delivery_cost}",
            f"Total Cost: GHS {round(sum((payable_amount, delivery_cost)), 2)}",
        ]
        return header, ["Confirm Order"]

    # noinspection PyMethodMayBeStatic
    def exchange_summary(
        self, exchange_cylinder: dict, newgas_cylinder: dict, delivery: dict
    ):
        """Serves the menu for cylinder deposit summary"""
        exchange_cost = newgas_cylinder.get("exchange_deposit_cost")
        newgas_cost = newgas_cylinder.get("original_deposit_cost")
        top_up = Decimal(newgas_cylinder.get("deposit_cost"))
        payable_amount = Decimal(newgas_cylinder.get("payable_amount"))
        gas_cost = Decimal(newgas_cylinder.get("gas_cost"))
        delivery_cost = Decimal(delivery.get("cost"))
        header = [
            f"Deposit Cylinder: {exchange_cylinder.get('label')} | GHS {exchange_cost}",
            f"NewGas Cylinder: {newgas_cylinder.get('label')} | GHS {newgas_cost}",
            f"Top Up: GHS {top_up}",
            f"Gas Cost: GHS {gas_cost}",
            f"Delivery Charge: GHS {delivery_cost}",
            f"Total Cost: GHS {round(sum((payable_amount, delivery_cost)), 2)}",
        ]
        return header, ["Confirm Order"]
