from app.enums import TelcoEnum
from app.repositories import UserRepository
from app.services import RedisService

from .base_menu_controller import BaseMenu


class AccountController(BaseMenu):
    """Serves account callbacks"""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_service: RedisService,
    ):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, session_id: str, telco: TelcoEnum):
        self.telco = telco
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler") or "_home")
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        self.stack_prompt(session_id=session.get("session_id"), prompt="base_menu")
        self.set_handler(session_id=session.get("session_id"), method="_home_option")
        menu_text = {
            "header": [
                "Account Balance:",
                "Deposit Cost: 6KG Steel | GHS 100",
                "Gas Cost: GHS 100",
            ],
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        self.update_session(session_id=session.get("session_id"), obj_in=session)
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(
                telco=self.telco,
                menu=self.registered_user_menu(session_id=session.get("session_id")),
            )
        )

    def _home_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "0":
            self.set_handler(session_id=session_id, method="_home")
            return self.ussd_back(session_id, session=session)
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "invalid input"}
            ),
        )
