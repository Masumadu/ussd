from decimal import Decimal

from app.core.exceptions import AppException
from app.repositories import UserRepository
from app.services import NewgasService, RedisService


class UpgradeController:
    """Serves deposit callbacks"""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_service: RedisService,
        newgas_service: NewgasService,
    ):
        self.user_repository = user_repository
        self.redis_service = redis_service
        self.newgas_service = newgas_service

    def upgrade(self, user_id: str, phone: str, deposits: list):
        try:
            upgrade_cylinders, data_fields = self.newgas_service.get_upgrade_cylinders(
                user_id=user_id, phone=phone, customer_deposits=deposits
            )
            return upgrade_cylinders, data_fields
        except AppException.BadRequestException:
            return [], None

    def upgrade_cylinder_cost_details(
        self, user_id: str, phone: str, newgas_cylinder: dict, exchange_cylinder: dict
    ):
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
    def confirm(self, exchange: dict, upgrade: dict):
        up_cost = Decimal(upgrade.get("deposit_cost"))
        gas_cost = Decimal(upgrade.get("gas_cost"))
        header = [
            f"Deposit: {exchange.get('label')} | GHS {upgrade.get('exchange_deposit_cost')}",
            f"Upgrade {upgrade.get('label')} | GHS {upgrade.get('original_deposit_cost')}",
            f"Top Up: GHS {upgrade.get('deposit_cost')}",
            f"Gas Cost: GHS {upgrade.get('gas_cost')}",
            f"Total Cost: GHS {round(sum((up_cost, gas_cost)), 2)}",
        ]
        return header, ["Confirm Upgrade"]

    # noinspection PyMethodMayBeStatic
    def summary(self, newgas_cylinder: dict, delivery: dict):
        gas_cost = Decimal(newgas_cylinder.get("gas_cost"))
        delivery_cost = Decimal(delivery.get("cost"))
        dep_cost = Decimal(newgas_cylinder.get("deposit_cost"))
        header = [
            f"Upgrade Size: {newgas_cylinder.get('label')}",
            f"Top Up: {newgas_cylinder.get('deposit_cost')}",
            f"Gas Cost: GHS {gas_cost}",
            f"Delivery Charge: GHS {delivery_cost}",
            f"Total Cost: GHS {sum((gas_cost, dep_cost, delivery_cost))}",
        ]
        return header, ["Confirm Order"]
