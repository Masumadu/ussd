import re

from app.repositories import UserRepository
from app.services import RedisService

from .base_menu_controller import BaseMenuController


class UnregisteredUserController(BaseMenuController):
    """Serves registration callbacks"""

    def __init__(self, user_repository: UserRepository, redis_service: RedisService):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service):
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler") or "_home")
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        self.set_handler(method="_home_option", session_id=session.get("session_id"))
        return self.ussd_proceed(menu=self.unregistered_user_menu())

    def _home_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            return self._get_name(session=session)
        return self.ussd_end(session_id=session_id, menu={"header": "invalid input"})

    def _get_name(self, session: dict, **kwargs):
        self.set_handler(
            session_id=session.get("session_id"), method="_get_name_option"
        )
        return self.ussd_proceed(menu={"header": ["Enter Name:"]})

    def _get_name_option(self, session: dict, **kwargs):
        user_input: str = session.get("current_input")
        session_id = session.get("session_id")
        if not re.match(r"^[A-Za-z\s]+$", user_input.strip()):
            return self.ussd_end(
                session_id=session_id,
                menu={"header": ["only alphabets are allowed"]},
            )
        return self._get_address(session=session)

    def _get_address(self, session: dict):
        self.set_handler(
            session_id=session.get("session_id"), method="_get_address_option"
        )
        return self.ussd_proceed(
            menu={"header": "Enter your digital address/location:"}
        )

    def _get_address_option(self, session: dict, **kwargs):
        user_input: str = session.get("current_input")
        session_id = session.get("session_id")
        if not re.match(r"^[A-Za-z][A-Za-z0-9-]*$", user_input.strip()):
            return self.ussd_end(
                session_id=session_id,
                menu={"header": "only alphanumeric and hyphens are allowed"},
            )
        return self._get_pin(session=session)

    def _get_pin(self, session: dict):
        self.set_handler(session_id=session.get("session_id"), method="_get_pin_option")
        return self.ussd_proceed(menu={"header": "Enter a 4 digit pin\n\nCreate pin"})

    def _get_pin_option(self, session: dict, **kwargs):
        user_input: str = session.get("current_input")
        session_id = session.get("session_id")
        if not re.match(r"([0-9]{4}$)", user_input.strip()):
            return self.ussd_end(session_id=session_id, menu={"header": "invalid pin"})
        return self._confirm_pin(session=session)

    def _confirm_pin(self, session: dict):
        self.set_handler(
            session_id=session.get("session_id"), method="_confirm_pin_option"
        )
        return self.ussd_proceed(menu={"header": "Confirm pin"})

    def _confirm_pin_option(self, session: dict, **kwargs):
        user_input: str = session.get("current_input")
        previous_inputs = session.get("previous_inputs")
        session_id = session.get("session_id")
        if user_input != previous_inputs[-2]:
            return self.ussd_end(
                session_id=session_id, menu={"header": "pin does not match"}
            )
        return self._register_user(session=session)

    def _register_user(self, session: dict):
        previous_inputs = session.get("previous_inputs")
        self.user_repository.create(
            obj_in={
                "name": previous_inputs[-4],
                "phone": session.get("phone"),
                "gp_address_code": previous_inputs[-3],
                "pin": previous_inputs[-1],
            }
        )
        menu_text = {
            "header": [
                "Registration is initiated!",
                "Onboarding is under process.",
                "Our customer care will reach out to you to finalize the process.Thank You!!",
            ]
        }
        return self.ussd_end(session_id=session.get("session_id"), menu=menu_text)

    def _review(self, session: dict, **kwargs):
        menu_text = {
            "header": [
                "Your onboarding is currently under process and",
                "our onboarding Agent will contact you shortly.",
                "Kindly contact customer service (020040090) if",
                "you don't receive a response within next 24 hours.",
            ]
        }
        return self.ussd_end(session_id=session.get("session_id"), menu=menu_text)
