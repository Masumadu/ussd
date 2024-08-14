import re

from app.enums import RegularExpressionEnum
from app.models import UserModel
from app.repositories import UserAddressRepository, UserRepository
from app.services import NewgasService, RedisService

from .base_menu_controller import BaseMenuController


class UnregisteredUserController(BaseMenuController):
    """Serves registration callbacks"""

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
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler") or "_home")
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        self.set_handler(method="_home_option", session_id=session.get("id"))
        return self.ussd_proceed(
            menu=self.unregistered_user_menu(), session_id=session.get("id"), **kwargs
        )

    def _home_option(self, session: dict):
        selected_option = session.get("current_input")
        if selected_option == "1":
            return self._get_name(session=session)
        return self.ussd_retry(session_id=session.get("id"), prompt="_home")

    def _get_name(self, session: dict):
        self.set_handler(session_id=session.get("id"), method="_get_name_option")
        return self.ussd_proceed(
            menu={"header": ["Enter Name:"]}, session_id=session.get("id")
        )

    def _get_name_option(self, session: dict):
        user_input: str = session.get("current_input")
        session_id = session.get("id")
        if not re.match(RegularExpressionEnum.name.value, user_input.strip()):
            return self.ussd_end(
                session_id=session_id,
                menu={
                    "header": [
                        "Format of name entered is invalid.\nPlease check and try again"
                    ]
                },
            )
        session["name"] = user_input
        self.update_session(session_id, session)
        return self._get_address(session=session)

    def _get_address(self, session: dict):
        self.set_handler(session_id=session.get("id"), method="_get_address_option")
        return self.ussd_proceed(
            menu={"header": "Enter your digital address/location:"},
            session_id=session.get("id"),
        )

    def _get_address_option(self, session: dict, **kwargs):
        user_input: str = session.get("current_input")
        session_id = session.get("id")
        if not re.match(RegularExpressionEnum.gp_address.value, user_input.strip()):
            return self.ussd_end(
                session_id=session_id,
                menu={
                    "header": [
                        "Format of address entered is invalid.\nPlease check and try again"
                    ]
                },
            )
        session["address"] = user_input
        self.update_session(session_id, session)
        return self._register_user(session=session)

    # def _get_pin(self, session: dict):
    #     self.set_handler(session_id=session.get("id"), method="_get_pin_option")
    #     return self.ussd_proceed(
    #         menu={"header": "Enter a 4 digit pin\n\nCreate pin"},
    #         session_id=session.get("id"),
    #     )

    # def _get_pin_option(self, session: dict, **kwargs):
    #     user_input: str = session.get("current_input")
    #     session_id = session.get("id")
    #     if not re.match(RegularExpressionEnum.pin.value, user_input.strip()):
    #         return self.ussd_end(
    #             session_id=session_id,
    #             menu={
    #                 "header": [
    #                     "Format of pin entered is invalid.\nPlease check and try again"
    #                 ]
    #             },
    #         )
    #     session["pin"] = user_input
    #     self.update_session(session_id, session)
    #     return self._confirm_pin(session=session)

    # def _confirm_pin(self, session: dict, **kwargs):
    #     self.stack_prompt(session_id=session.get("id"), prompt="_confirm_pin")
    #     self.set_handler(session_id=session.get("id"), method="_confirm_pin_option")
    #     return self.ussd_proceed(
    #         menu={"header": "Confirm pin"}, session_id=session.get("id"), **kwargs
    #     )

    # def _confirm_pin_option(self, session: dict):
    #     user_input: str = session.get("current_input")
    #     pin = session.get("pin")
    #     if user_input != pin:
    #         return self.ussd_retry(
    #             session_id=session.get("id"),
    #             prompt="_confirm_pin",
    #             msg="pin do not match, please try again.",
    #         )
    #     return self._register_user(session=session)

    def _register_user(self, session: dict):
        self._create_lead(session)
        menu_text = {
            "header": [
                "Registration is initiated!",
                "Onboarding is under process.",
                "Our customer care will reach out to you to finalize the process.Thank You!!",
            ]
        }
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)

    def _create_lead(self, session: dict) -> UserModel:
        # create the lead on NewGas
        self.newgas_service.create_lead(
            obj_data={
                "name": session.get("name"),
                "phone": session.get("phone"),
            }
        )
        user = self.user_repository.create(
            obj_in={
                "name": session.get("name"),
                "phone": session.get("phone"),
            }
        )
        self.user_address_repository.create(
            obj_in={"user_id": user.id, "address_code": session.get("address")}
        )
        return user

    def _review(self, session: dict, **kwargs):
        menu_text = {
            "header": [
                "Your onboarding is currently under process and",
                "our onboarding Agent will contact you shortly.",
                "Kindly contact customer service (020040090) if",
                "you don't receive a response within next 24 hours.",
            ]
        }
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
