from collections import defaultdict

from app.core.exceptions import AppException
from app.services import NewgasService


class RefillController:
    """Serves the menu for account flow"""

    def __init__(self, newgas_service: NewgasService):
        self.newgas_service = newgas_service

    def get_refill_cylinders(self, customer: dict, address: dict):
        """Handles ussd calls to NewGas for customer deposits"""
        try:
            return self.newgas_service.get_refill_cylinders(
                customer=customer, address_id=address.get("id")
            )
        except AppException.BadRequestException:
            return [], []

    # noinspection PyMethodMayBeStatic
    def summary(self, cylinders: list, order_detail: dict):
        """Serves the menu for refill summary"""
        data = defaultdict(list)
        delivery_cost = order_detail.get("delivery_cost")
        payable = order_detail.get("payable_amount")
        for cylinder in cylinders:
            for key, value in cylinder.items():
                data[key].append(value)
        gas_cost = "|".join([f"GHS {item}" for item in data.get("gas_cost")])
        label = "|".join(data.get("label"))
        header = f"Cylinder: {label}\nGas Cost: {gas_cost}\nDelivery: GHS {delivery_cost}\nTotal: GHS {payable}\nDelivered in 24hrs"  # noqa
        return header, ["Confirm Refill"]
