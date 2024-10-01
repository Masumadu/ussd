from app.core.exceptions import AppException
from app.services import NewgasService, RedisService


class RefillController:
    """Serves deposit callbacks"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        # order_controller: OrderController
    ):
        self.redis_service = redis_service
        # self.order_controller = order_controller
        self.newgas_service = newgas_service
        # super().__init__(redis_service, newgas_service)

    def refill(self, user_id: str, phone: str):
        try:
            (
                newgas_cylinders,
                data_fields,
            ) = self.newgas_service.get_refill_cylinders(user_id=user_id, phone=phone)
            if len(newgas_cylinders) == 1:
                newgas_cylinder = newgas_cylinders[0]
                header = [
                    f"You deposit with Newgas is a {newgas_cylinder.get('label')} cylinder",
                    f"Gas Cost: GHS {newgas_cylinder.get('gas_cost')}",
                    f"Total Cost: GHS {newgas_cylinder.get('gas_cost')}",
                ]
                options = ["confirm order"]
            else:
                header = "please select the size to refill"
                options = newgas_cylinders
            return header, options, data_fields
        except AppException.BadRequestException:
            header = "refill cylinders not found. kindly make a deposit"
            return header, None, None
        # return header, newgas_cylinders, data_fields
        # try:
        #     self.user_order_repository.find(
        #         {"user_id": session.get("user_id"), "status": "active"}
        #     )
        #     return self._pending_refill(session_id)
        # except AppException.NotFoundException:
        #     try:
        #         self.user_upgrade_repository.find({"user_id": session.get("user_id")})
        #         return self._upgrade_exist(session)
        #     except AppException.NotFoundException:
        #         self.set_handler(session_id=session_id, method="_home_option")
        #         menu_text = {
        #             "header": [
        #                 "You deposit with Newgas is a 6Kg Steel cylinder",
        #                 "Gas Cost: GHS 57",
        #                 "Total Cost: GHS 57",
        #             ],
        #             "1": "Confirm Order",
        #             "0": "Back",
        #         }
        #         return self.ussd_proceed(
        #             menu=menu_text, session_id=session_id, **kwargs
        #         )

    def _home_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_home")
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _pending_refill(self, session_id):
        self.set_handler(session_id=session_id, method="_pending_refill_option")
        return self.ussd_proceed(
            menu={"header": "Pending refill ongoing", "0": "Back"},
            session_id=session_id,
        )

    def _pending_refill_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "0":
            return self.ussd_back(
                session_id=session_id,
                session=self.set_handler(session_id=session_id, method="_home_option"),
            )
        return self.ussd_retry(session_id=session_id, prompt="_pending_refill")

    def _upgrade_exist(self, session: dict, **kwargs):
        self.set_handler(session_id=session.get("id"), method="_upgrade_exist_option")
        menu_text = {
            "header": "Please select the size to refill",
            "1": "6kg Steel",
            "2": "12kg Steel",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _upgrade_exist_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option in ["1", "2"]:
            return self._upgrade_refill(session)
        elif selected_option == "0":
            return self.ussd_back(
                session_id=session_id,
                session=self.set_handler(session_id=session_id, method="_home_option"),
            )
        return self.ussd_retry(session_id=session_id, prompt="_cash_deposit")

    def _upgrade_refill(self, session: dict, **kwargs):
        self.set_handler(session_id=session.get("id"), method="_upgrade_refill_option")
        self.stack_prompt(session_id=session.get("id"), prompt="_upgrade_exist")
        menu_text = {
            "header": [
                "Deposit: 3kg Steel | GHS 50",
                "Upgrade: 6kg Steel | GHS 50",
                "Gas Cost: GHS 40",
                "Total Cost: GHS 90",
            ],
            "1": "Confirm Order",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _upgrade_refill_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_upgrade_refill")
            return self.payment_gateway(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_upgrade_refill")
