from app.enums import TelcoEnum
from app.repositories import UserRepository
from app.services import RedisService

from .payment_controller import PaymentController


class RefillController(PaymentController):
    """Serves deposit callbacks"""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_service: RedisService,
    ):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, session_id: str, telco: TelcoEnum):
        session = self.get_session(session_id=session_id)
        self.telco = telco
        self.init_flow(session=session, handler=session.get("handler") or "_home")
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        self.update_session(session_id=session.get("session_id"), obj_in=session)
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(
                telco=self.telco,
                menu=self.registered_user_menu(session_id=session.get("session_id")),
            )
        )

    def _home(self, session: dict, **kwargs):
        session_id: str = session.get("session_id")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        if self.get_user_data(session_id).has_refill:
            return self._pending_refill(session_id)
        if self.get_user_data(session_id=session_id).has_upgrade:
            return self._upgrade_exist(session)
        self.set_handler(session_id=session_id, method="_home_option")
        menu_text = {
            "header": [
                "You deposit with Newgas is a 6Kg Steel cylinder",
                "Gas Cost: GHS 57",
                "Total Cost: GHS 57",
            ],
            "1": "Confirm Order",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _home_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_home")
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id, session=session)
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "invalid input"}
            ),
        )

    def _pending_refill(self, session_id):
        self.set_handler(session_id=session_id, method="_pending_refill_option")
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "Pending refill ongoing", "0": "Back"}
            )
        )

    def _pending_refill_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "0":
            return self.ussd_back(
                session_id,
                session=self.set_handler(session_id=session_id, method="_home_option"),
            )
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "invalid input"}
            )
        )

    def _upgrade_exist(self, session: dict, **kwargs):
        self.set_handler(
            session_id=session.get("session_id"), method="_upgrade_exist_option"
        )
        menu_text = {
            "header": "Please select the size to refill",
            "1": "6kg Steel",
            "2": "12kg Steel",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _upgrade_exist_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option in ["1", "2"]:
            return self._upgrade_refill(session)
        elif selected_option == "0":
            return self.ussd_back(
                session_id=session_id,
                session=self.set_handler(session_id=session_id, method="_home_option"),
            )
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "invalid input"}
            ),
        )

    def _upgrade_refill(self, session: dict, **kwargs):
        self.set_handler(
            session_id=session.get("session_id"), method="_upgrade_refill_option"
        )
        self.stack_prompt(session_id=session.get("session_id"), prompt="_upgrade_exist")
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
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _upgrade_refill_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_upgrade_refill")
            return self.payment_gateway(session)
        elif selected_option == "0":
            return self.ussd_back(session_id, session=session)
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "invalid input"}
            ),
        )
