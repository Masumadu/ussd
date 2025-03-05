from app.core.exceptions import AppException
from app.services import NewgasService


class RefillController:
    """Serves the menu for account flow"""

    def __init__(self, newgas_service: NewgasService):
        self.newgas_service = newgas_service

    def refill(self, user_id: str, phone: str, deposit: dict):
        """Handles ussd calls to NewGas for refill cylinders"""
        try:
            return self.newgas_service.get_refill_cylinder(
                user_id=user_id, phone=phone, customer_deposit=deposit
            )
        except AppException.BadRequestException:
            return {}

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
    def summary(self, newgas_cylinder: dict, delivery: dict):
        """Serves the menu for refill summary"""
        gas_cost = newgas_cylinder.get("gas_cost")
        delivery_cost = delivery.get("cost")
        header = f"Size: {newgas_cylinder.get('label')}\nGas Cost: GHS {gas_cost}\nDelivery Charge: GHS {delivery_cost}\nDelivery Time: 24hrs\nTotal Cost: GHS {round(sum((float(gas_cost), float(delivery_cost))), 2)}"  # noqa
        return header, ["Confirm Order"]
