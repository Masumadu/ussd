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

    def confirm(self, deposit: dict, upgrade: dict):
        up_cost = Decimal(upgrade.get("deposit_cost"))
        gas_cost = Decimal(upgrade.get("gas_cost"))
        header = [
            f"Deposit: {deposit.get('label')} | GHS {deposit.get('deposit_cost')}",
            f"Upgrade {upgrade.get('label')} | GHS {up_cost}",
            f"Gas Cost: GHS {upgrade.get('gas_cost')}",
            f"Total Cost: GHS {round(sum((up_cost, gas_cost)), 2)}",
        ]
        return header, ["confirm order"]

    def summary(self, data: dict):
        deposit_cost_details, data_fields = self.newgas_service.order_cost_details(
            cylinder=data.get("cylinder_id"),
            type_=data.get("order_type"),
            user_id=data.get("user_id"),
            phone=data.get("phone"),
        )
        gas_cost = Decimal(deposit_cost_details.get("gas_cost"))
        delivery_cost = Decimal(data.get("delivery_cost"))
        header = [
            f"Cylinder Size: {data.get('label')}",
            f"Gas Cost: GHS {gas_cost}",
            f"Delivery Charge: GHS {delivery_cost}",
            f"Total Cost: GHS {sum((gas_cost, delivery_cost))}",
        ]
        return header, ["confirm order"]

    # def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
    #     self.telco_ussd_service = telco_ussd_service
    #     session = self.get_session(session_id=session_id)
    #     self.init_flow(session=session, handler=session.get("handler"))
    #     return self.execute(session_id=session_id)
    #
    # def base_menu(self, session: dict, **kwargs):
    #     session["base_option"] = None
    #     session_id = session.get("id")
    #     self.update_session(session_id=session_id, obj_in=session)
    #     return self.ussd_proceed(
    #         menu=self.registered_user_menu(session_id=session_id), session_id=session_id
    #     )
    #
    # def _home(self, session: dict, **kwargs):
    #     session_id = session.get("id")
    #     self.stack_prompt(session_id=session_id, prompt="base_menu")
    #     self.set_handler(session_id=session_id, method="_home_option")
    #     menu_text = {
    #         "header": [
    #             "Your deposit with Newgas is a 3Kg steel cylinder",
    #             "Select an Upgrade:",
    #         ],
    #         "1": "6kg Steel",
    #         "2": "12kg Steel",
    #         "0": "Back",
    #     }
    #     return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)
    #
    # def _home_option(self, session: dict):
    #     selected_option = session.get("current_input")
    #     session_id = session.get("id")
    #     if selected_option in ["1", "2"]:
    #         return self._cylinder_upgrade(session=session)
    #     elif selected_option == "0":
    #         self.set_handler(session_id=session_id, method="_home")
    #         return self.ussd_back(session_id=session_id, session=session)
    #     return self.ussd_retry(session_id=session_id, prompt="_home")
    #
    # def _cylinder_upgrade(self, session: dict):
    #     session_id = session.get("id")
    #     self.stack_prompt(session_id=session_id, prompt="_home")
    #     self.set_handler(session_id=session_id, method="_cylinder_upgrade_option")
    #     menu_text = {
    #         "header": [
    #             "Deposit : 3kg Steel | GHS 50",
    #             "Upgrade : 6kg Steel | GHS 100",
    #             "Gas Cost: GHS 40",
    #             "Total Cost: GHS 90",
    #         ],
    #         "1": "Confirm Order",
    #         "0": "Back",
    #     }
    #     return self.ussd_proceed(menu=menu_text, session_id=session_id)
    #
    # def _cylinder_upgrade_option(self, session: dict):
    #     selected_option = session.get("current_input")
    #     session_id = session.get("id")
    #     if selected_option == "1":
    #         self.stack_prompt(session_id=session_id, prompt="_cylinder_upgrade")
    #         return self.payment_gateway(session=session)
    #     elif selected_option == "0":
    #         return self.ussd_back(session_id=session_id, session=session)
    #     else:
    #         return self.ussd_retry(session_id=session_id, prompt="_cylinder_upgrade")
