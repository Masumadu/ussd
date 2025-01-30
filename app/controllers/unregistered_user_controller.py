import re

from app.enums import RegularExpressionEnum
from app.models import UserModel
from app.repositories import UserAddressRepository, UserRepository
from app.services import NewgasService, RedisService

from .base_menu_controller import BaseMenuController


class UnregisteredUserController(BaseMenuController):
    """Serves the menu for unregistered users flow"""

    def __init__(
        self,
        user_repository: UserRepository,
        user_address_repository: UserAddressRepository,
        redis_service: RedisService,
        newgas_service: NewgasService,
    ):
        self.user_repository = user_repository
        self.user_address_repository = user_address_repository
        self.redis_service = redis_service
        self.newgas_service = newgas_service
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
        data = self.unregistered_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict):
        """Handles input on the home menu"""
        selected_option = session.get("current_input")
        if selected_option == "1":
            return self._get_name(session=session)
        return self.ussd_retry(session_id=session.get("id"), prompt="_home")

    def _get_name(self, session: dict):
        """Serves the menu for name"""
        self.set_handler(session_id=session.get("id"), method="_get_name_option")
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header="Enter Your Fullname:"
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"))

    def _get_name_option(self, session: dict):
        """Handles the input on the name menu"""
        user_input: str = session.get("current_input")
        session_id = session.get("id")
        if not re.match(RegularExpressionEnum.name.value, user_input.strip()):
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header="Format of name entered is invalid\n Please check and try again",
            )
            return self.ussd_end(session_id=session_id, menu=menu_text)
        session["name"] = user_input
        self.update_session(session_id, session)
        return self._get_address(session=session)

    def _get_address(self, session: dict):
        """Serves the menu for address"""
        self.set_handler(session_id=session.get("id"), method="_get_address_option")
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header="Enter your digital address/location:"
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"))

    def _get_address_option(self, session: dict, **kwargs):
        """Handles the input on the address menu"""
        user_input: str = session.get("current_input")
        session_id = session.get("id")
        session["address"] = user_input
        self.update_session(session_id, session)
        return self._register_user(session=session)

    def _register_user(self, session: dict):
        self._create_lead(session)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header="Registration is initiated! Onboarding is under process. Our customer care will reach out to you to finalize the process.Thank You!!",  # noqa
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)

    def _create_lead(self, session: dict) -> UserModel:
        """Handles ussd callbacks to NewGas to capture user data"""
        newgas_lead = self.newgas_service.create_lead(
            obj_data={
                "name": session.get("name"),
                "phone": session.get("phone"),
                "location": session.get("address"),
            }
        )
        user = self.user_repository.create(
            obj_in={
                "name": session.get("name"),
                "phone": session.get("phone"),
                "newgas_lead_id": newgas_lead.get("user_data", {}).get("id"),
            }
        )
        self.user_address_repository.create(
            obj_in={"user_id": user.id, "address": session.get("address")}
        )
        return user

    def _review(self, session: dict, **kwargs):
        """Serves the menu for unverified users"""
        data = self.unverified_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=data.get("header")
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
