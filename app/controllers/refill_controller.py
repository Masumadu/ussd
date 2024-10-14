from decimal import Decimal

from app.core.exceptions import AppException
from app.services import NewgasService, RedisService

from .deposit_controller import DepositController


class RefillController:
    """Serves the menu for account flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        deposit_controller: DepositController,
    ):
        self.redis_service = redis_service
        self.deposit_controller = deposit_controller
        self.newgas_service = newgas_service

    def refill(self, user_id: str, phone: str, deposits: list):
        """Handles ussd calls to NewGas for refill cylinders"""
        try:
            refill_cylinders, data_fields = self.newgas_service.get_refill_cylinders(
                user_id=user_id, phone=phone, customer_deposits=deposits
            )
            return refill_cylinders, data_fields
        except AppException.BadRequestException:
            return [], None

    def refill_cylinder_cost_details(
        self, user_id: str, phone: str, newgas_cylinder: dict, exchange_cylinder: dict
    ):
        """Handles ussd calls to NewGas for refill cylinder pricing"""
        cost_details, _ = self.newgas_service.order_cost_details(
            user_id=user_id,
            phone=phone,
            newgas_cylinder=newgas_cylinder.get("id"),
            exchange_cylinder=exchange_cylinder.get("id"),
            order_type="refill",
            deposit_amount=exchange_cylinder.get("token_amount"),
        )
        return {**newgas_cylinder, **cost_details}

    # noinspection PyMethodMayBeStatic
    def confirm(self, newgas_cylinder: dict):
        """Serves the menu for refill confirmation"""
        header = [
            f"Refill Cylinder: {newgas_cylinder.get('label')}",
            f"Gas Cost: GHS {newgas_cylinder.get('gas_cost')}",
            f"Total Cost: GHS {newgas_cylinder.get('gas_cost')}",
        ]
        return header, ["confirm refill"]

    # noinspection PyMethodMayBeStatic
    def summary(self, newgas_cylinder: dict, delivery: dict):
        """Serves the menu for refill summary"""
        gas_cost = Decimal(newgas_cylinder.get("gas_cost"))
        delivery_cost = Decimal(delivery.get("cost"))
        header = [
            f"Cylinder Size: {newgas_cylinder.get('label')}",
            f"Gas Cost: GHS {newgas_cylinder.get('gas_cost')}",
            f"Delivery Charge: GHS {delivery.get('cost')}",
            f"Total Cost: GHS {round(sum((gas_cost, delivery_cost)), 2)}",
        ]
        return header, ["confirm order"]
