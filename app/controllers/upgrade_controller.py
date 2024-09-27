from app.core.service_interfaces import UssdServiceInterface
from app.repositories import UserRepository
from app.services import NewgasService, RedisService

from .payment_controller import PaymentController


class UpgradeController(PaymentController):
    """Serves deposit callbacks"""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_service: RedisService,
        newgas_service: NewgasService,
    ):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service, newgas_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        session_id = session.get("id")
        self.update_session(session_id=session_id, obj_in=session)
        return self.ussd_proceed(
            menu=self.registered_user_menu(session_id=session_id), session_id=session_id
        )

    def _home(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        self.set_handler(session_id=session_id, method="_home_option")
        menu_text = {
            "header": [
                "Your deposit with Newgas is a 3Kg steel cylinder",
                "Select an Upgrade:",
            ],
            "1": "6kg Steel",
            "2": "12kg Steel",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _home_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option in ["1", "2"]:
            return self._cylinder_upgrade(session=session)
        elif selected_option == "0":
            self.set_handler(session_id=session_id, method="_home")
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _cylinder_upgrade(self, session: dict):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_home")
        self.set_handler(session_id=session_id, method="_cylinder_upgrade_option")
        menu_text = {
            "header": [
                "Deposit : 3kg Steel | GHS 50",
                "Upgrade : 6kg Steel | GHS 100",
                "Gas Cost: GHS 40",
                "Total Cost: GHS 90",
            ],
            "1": "Confirm Order",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id)

    def _cylinder_upgrade_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_cylinder_upgrade")
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_cylinder_upgrade")
