from app.repositories import UserRepository
from app.services import RedisService

from .base_menu_controller import BaseMenuController


class AccountController(BaseMenuController):
    """Serves account callbacks"""

    def __init__(self, user_repository: UserRepository, redis_service: RedisService):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, phone: str, telco_ussd_service):
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(phone=phone)
        self.init_flow(session=session, handler=session.get("handler") or "_home")
        return self.execute(phone=phone)

    def _home(self, session: dict, **kwargs):
        self.stack_prompt(phone=session.get("phone"), prompt="base_menu")
        self.set_handler(phone=session.get("phone"), method="_home_option")
        menu_text = {
            "header": [
                "Account Balance:",
                "Deposit Cost: 6KG Steel | GHS 100",
                "Gas Cost: GHS 100",
            ],
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        self.update_session(phone=session.get("phone"), obj_in=session)
        return self.ussd_proceed(
            menu=self.registered_user_menu(phone=session.get("phone")),
        )

    def _home_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        phone = session.get("phone")
        if selected_option == "0":
            self.set_handler(phone=phone, method="_home")
            return self.ussd_back(phone, session=session)
        return self.ussd_end(phone=phone, menu={"header": "invalid input"})
