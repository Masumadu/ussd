from app.repositories import UserRepository
from app.services import RedisService

from .payment_controller import PaymentController


class UpgradeController(PaymentController):
    """Serves deposit callbacks"""

    def __init__(self, user_repository: UserRepository, redis_service: RedisService):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, phone: str, telco_ussd_service):
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(phone=phone)
        self.init_flow(session=session, handler=session.get("handler") or "_home")
        return self.execute(phone=phone)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        self.update_session(phone=session.get("phone"), obj_in=session)
        return self.ussd_proceed(
            menu=self.registered_user_menu(phone=session.get("phone")),
        )

    def _home(self, session: dict, **kwargs):
        self.stack_prompt(phone=session.get("phone"), prompt="base_menu")
        self.set_handler(phone=session.get("phone"), method="_home_option")
        menu_text = {
            "header": [
                "Your deposit with Newgas is a 3Kg steel cylinder",
                "Select an Upgrade:",
            ],
            "1": "6kg Steel",
            "2": "12kg Steel",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text)

    def _home_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        phone = session.get("phone")
        if selected_option in ["1", "2"]:
            return self._cylinder_upgrade(session=session)
        elif selected_option == "0":
            self.set_handler(phone=phone, method="_home")
            return self.ussd_back(phone, session=session)
        return self.ussd_end(phone=phone, menu={"header": "invalid input"})

    def _cylinder_upgrade(self, session: dict):
        phone = session.get("phone")
        self.stack_prompt(phone=phone, prompt="_home")
        self.set_handler(phone=phone, method="_cylinder_upgrade_option")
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
        return self.ussd_proceed(menu=menu_text)

    def _cylinder_upgrade_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        phone = session.get("phone")
        if selected_option == "1":
            self.stack_prompt(phone=phone, prompt="_cylinder_upgrade")
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(phone=phone, session=session)
        else:
            return self.ussd_end(phone=phone, menu={"header": "invalid input"})
