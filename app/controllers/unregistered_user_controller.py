from app.models import UserModel
from app.repositories import UserRepository
from app.services import NewgasService, RedisService

from .base_menu_controller import BaseMenuController
from .registered_user_controller import RegisteredUserController


class UnregisteredUserController(BaseMenuController):
    """Serves the menu for unregistered users flow"""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_service: RedisService,
        newgas_service: NewgasService,
        registered_user_controller: RegisteredUserController,
    ):
        self.user_repository = user_repository
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.registered_user_controller = registered_user_controller
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service):
        """Serves the appropriate menu"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        self.set_handler(method="_home_option", session_id=session.get("id"))
        header, options = self.unregistered_user_menu(session.get("phone")).values()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=header, options=options
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict):
        """Handles input on the home menu"""
        selected_option = session.get("current_input")
        if selected_option == "1":
            return self._register_user(session=session)
        return self.ussd_retry(session_id=session.get("id"), prompt="_home")

    def _register_user(self, session: dict):
        self._create_lead(session)
        data = self.registered_lead_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=data.get("header")
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)

    def _create_lead(self, session: dict) -> UserModel:
        """Handles ussd callbacks to NewGas to capture user data"""
        newgas_lead = self.newgas_service.create_lead(
            obj_data={"phone": session.get("phone")}
        )
        user = self.user_repository.create(
            obj_in={
                "phone": session.get("phone"),
                "newgas_lead_id": newgas_lead.get("user_data", {}).get("id"),
            }
        )
        return user

    def _review(self, session: dict, **kwargs):
        """Serves the menu for unverified users"""
        data = self.unverified_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=data.get("header")
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
