from decimal import Decimal

from app.services import NewgasService, RedisService

from .order_controller import OrderController


class DepositController:
    """Serves deposit callbacks"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        order_controller: OrderController,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.order_controller = order_controller

    def pending_order(self, user_id: str, phone: str) -> bool:
        active_order, _ = self.order_controller.get_active_order(
            user_id=user_id, phone=phone
        )
        return active_order

    # noinspection PyMethodMayBeStatic
    def home(self):
        header = "select your preferred deposit"
        options = ["cash deposit", "cylinder deposit"]
        return header, options

    def cash_cylinders(self, user_id: str, phone: str):
        header = "cash deposit is the monetary value paid for the cylinder. select your preferred cylinder size"  # noqa
        (
            newgas_cylinders,
            data_fields,
        ) = self.newgas_service.get_newgas_cylinders(user_id=user_id, phone=phone)
        return header, newgas_cylinders, data_fields

    def cash_cylinder_cost_details(
        self, user_id: str, phone: str, newgas_cylinder: dict
    ):
        cost_details, _ = self.newgas_service.order_cost_details(
            user_id=user_id, phone=phone, newgas_cylinder=newgas_cylinder.get("id")
        )
        return {**newgas_cylinder, **cost_details}

    def exchange_cylinders(self, user_id: str, phone: str):
        header = "Select your preferred cylinder size to use as deposit"
        (
            newgas_cylinders,
            data_fields,
        ) = self.newgas_service.get_deposit_cylinders(user_id=user_id, phone=phone)
        return header, newgas_cylinders, data_fields

    def exchange_cylinder_cost_details(
        self, user_id: str, phone: str, newgas_cylinder: dict, exchange_cylinder: dict
    ):
        cost_details, _ = self.newgas_service.order_cost_details(
            user_id=user_id,
            phone=phone,
            newgas_cylinder=newgas_cylinder.get("id"),
            exchange_cylinder=exchange_cylinder.get("id"),
            order_type="exchange",
        )
        return {**newgas_cylinder, **cost_details}

    def customer_cylinders(self, user_id: str, phone: str):
        (
            newgas_cylinders,
            data_fields,
        ) = self.newgas_service.get_customer_deposits(user_id=user_id, phone=phone)
        return newgas_cylinders, data_fields

    # noinspection PyMethodMayBeStatic
    def cash_summary(self, newgas_cylinder: dict, delivery: dict):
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
        return header, ["confirm order"]

    # noinspection PyMethodMayBeStatic
    def exchange_summary(
        self, exchange_cylinder: dict, newgas_cylinder: dict, delivery: dict
    ):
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
        return header, ["confirm order"]
