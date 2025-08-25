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
            gas_cost = ",".join(
                f"{p.get('gas_cost')}" for p in products if p.get("gas_cost")
            )
            label = ",".join(f"{p.get('label')}" for p in products if p.get("label"))
            total_cost = round(sum(map(float, gas_cost.split(","))), 2)
            header = f"""
            Cylinder: {label}\n
            Gas Cost: {gas_cost}\n
            Delivery: GHS 0.00\n
            Total: GHS {total_cost}\n
            Delivered within 24hrs
            """
            return header, ["Confirm"]
        return None, []
