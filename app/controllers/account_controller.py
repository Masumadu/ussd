from app.core.service_interfaces import UssdServiceInterface
from app.repositories import UserRepository
from app.services import RedisService

from .base_menu_controller import BaseMenuController


class AccountController(BaseMenuController):
    """Serves the menu for account flow"""

    def __init__(self, user_repository: UserRepository, redis_service: RedisService):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for account flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        """Serves the base menu for back operations"""
        session["base_option"] = None
        self.update_session(session_id=session.get("id"), obj_in=session)
        data = self.registered_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"))

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        self.stack_prompt(session_id=session.get("id"), prompt="base_menu")
        self.set_handler(session_id=session.get("id"), method="_home_option")
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header="Account Balance:\n Deposit Cost: 6KG Steel | GHS 100\n Gas Cost: GHS 100",  # noqa
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict, **kwargs):
        """Handles user's input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "0":
            return self.ussd_back(session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")
