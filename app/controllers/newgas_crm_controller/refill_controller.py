from collections import defaultdict

from app.core.exceptions import AppException
from app.services import NewgasService


class RefillController:
    """Serves the menu for account flow"""

    def __init__(self, newgas_service: NewgasService):
        self.newgas_service = newgas_service

    async def refill(self, deposit: dict):
        """Handles ussd calls to NewGas for refill cylinders"""
        try:
            return await self.newgas_service.get_refill_cylinder(
                customer_deposit=deposit
            )
        except AppException.BadRequestException:
            return {}

    async def refill_cylinder_cost_details(self, newgas_cylinder: dict):
        """Handles ussd calls to NewGas for refill cylinder pricing"""
        product_details = await self.newgas_service.get_product_details(
            product_ids=[newgas_cylinder.get("id")]
        )
        return product_details

    # noinspection PyMethodMayBeStatic
    def summary(self, products: list):
        """Serves the menu for refill summary"""
        if products:
            data = defaultdict(list)
            for product in products:
                for key, value in product.items():
                    data[key].append(value)
            gas_cost = "|".join([f"GHS {item}" for item in data.get("gas_cost")])
            label = "|".join(data.get("label"))
            header = f"Cylinder: {label}\nGas Cost: {gas_cost}\nDelivery: GHS 0.00\nTotal: GHS {round(sum(data.get('gas_cost')), 2)}\nDelivered in 24hrs"  # noqa
            return header, ["Confirm Refill"]
        return None, []
