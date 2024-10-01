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

    def cash(self, user_id: str, phone: str):
        header = "cash deposit is the monetary value paid for the cylinder. select your preferred cylinder size"  # noqa
        (
            newgas_cylinders,
            data_fields,
        ) = self.newgas_service.get_cash_deposit_cylinders(user_id=user_id, phone=phone)
        return header, newgas_cylinders, data_fields

    def cylinder(self, user_id: str, phone: str):
        header = "Select your preferred cylinder size to use as deposit"
        (
            newgas_cylinders,
            data_fields,
        ) = self.newgas_service.get_cylinder_deposit_cylinders(
            user_id=user_id, phone=phone
        )
        return header, newgas_cylinders, data_fields

    def confirm(self, data: dict):
        deposit_cost_details, data_fields = self.newgas_service.order_cost_details(
            cylinder=data.get("cylinder_id"),
            type_=data.get("order_type"),
            user_id=data.get("user_id"),
            phone=data.get("phone"),
        )
        dep_cost = Decimal(deposit_cost_details.get("deposit_cost"))
        gas_cost = Decimal(deposit_cost_details.get("gas_cost"))
        delivery_cost = Decimal(data.get("delivery_cost"))
        header = [
            f"Deposit Cost: {data.get('label')} | GHS {dep_cost}",
            f"Gas Cost: GHS {gas_cost}",
            f"Delivery Charge: GHS {delivery_cost}",
            f"Total Cost: GHS {sum((dep_cost, gas_cost, delivery_cost))}",
        ]
        return header, ["confirm order"]
