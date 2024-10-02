from decimal import Decimal

from app.core.exceptions import AppException
from app.services import NewgasService, RedisService

from .deposit_controller import DepositController


class RefillController:
    """Serves deposit callbacks"""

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
        try:
            refill_cylinders, data_fields = self.newgas_service.get_refill_cylinders(
                user_id=user_id, phone=phone, customer_deposits=deposits
            )
            return refill_cylinders, data_fields
        except AppException.BadRequestException:
            return None, [], None

    def confirm(self, data: dict):
        header = [
            f"You deposit with Newgas is a {data.get('label')} cylinder",
            f"Gas Cost: GHS {data.get('gas_cost')}",
            f"Total Cost: GHS {data.get('gas_cost')}",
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

    # def _home_option(self, session: dict):
    #     selected_option = session.get("current_input")
    #     session_id = session.get("id")
    #     if selected_option == "1":
    #         self.stack_prompt(session_id=session_id, prompt="_home")
    #         return self.payment_gateway(session=session)
    #     elif selected_option == "0":
    #         return self.ussd_back(session_id=session_id, session=session)
    #     return self.ussd_retry(session_id=session_id, prompt="_home")
    #
    # def _pending_refill(self, session_id):
    #     self.set_handler(session_id=session_id, method="_pending_refill_option")
    #     return self.ussd_proceed(
    #         menu={"header": "Pending refill ongoing", "0": "Back"},
    #         session_id=session_id,
    #     )
    #
    # def _pending_refill_option(self, session: dict):
    #     selected_option = session.get("current_input")
    #     session_id = session.get("session_id")
    #     if selected_option == "0":
    #         return self.ussd_back(
    #             session_id=session_id,
    #             session=self.set_handler(session_id=session_id, method="_home_option"),
    #         )
    #     return self.ussd_retry(session_id=session_id, prompt="_pending_refill")
    #
    # def _upgrade_exist(self, session: dict, **kwargs):
    #     self.set_handler(session_id=session.get("id"), method="_upgrade_exist_option")
    #     menu_text = {
    #         "header": "Please select the size to refill",
    #         "1": "6kg Steel",
    #         "2": "12kg Steel",
    #         "0": "Back",
    #     }
    #     return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)
    #
    # def _upgrade_exist_option(self, session: dict):
    #     selected_option = session.get("current_input")
    #     session_id = session.get("id")
    #     if selected_option in ["1", "2"]:
    #         return self._upgrade_refill(session)
    #     elif selected_option == "0":
    #         return self.ussd_back(
    #             session_id=session_id,
    #             session=self.set_handler(session_id=session_id, method="_home_option"),
    #         )
    #     return self.ussd_retry(session_id=session_id, prompt="_cash_deposit")
    #
    # def _upgrade_refill(self, session: dict, **kwargs):
    #     self.set_handler(session_id=session.get("id"), method="_upgrade_refill_option")
    #     self.stack_prompt(session_id=session.get("id"), prompt="_upgrade_exist")
    #     menu_text = {
    #         "header": [
    #             "Deposit: 3kg Steel | GHS 50",
    #             "Upgrade: 6kg Steel | GHS 50",
    #             "Gas Cost: GHS 40",
    #             "Total Cost: GHS 90",
    #         ],
    #         "1": "Confirm Order",
    #         "0": "Back",
    #     }
    #     return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)
    #
    # def _upgrade_refill_option(self, session: dict):
    #     selected_option = session.get("current_input")
    #     session_id = session.get("id")
    #     if selected_option == "1":
    #         self.stack_prompt(session_id=session_id, prompt="_upgrade_refill")
    #         return self.payment_gateway(session)
    #     elif selected_option == "0":
    #         return self.ussd_back(session_id=session_id, session=session)
    #     return self.ussd_retry(session_id=session_id, prompt="_upgrade_refill")
