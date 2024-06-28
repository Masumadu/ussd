import re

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
        session["name"] = user_input
        self.update_session(session_id, session)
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
        session["address"] = user_input
        self.update_session(session_id, session)
        return self._get_pin(session=session)

    def _get_pin(self, session: dict):
        self.set_handler(session_id=session.get("session_id"), method="_get_pin_option")
        return self.ussd_proceed(menu={"header": "Enter a 4 digit pin\n\nCreate pin"})

    def _get_pin_option(self, session: dict, **kwargs):
        user_input: str = session.get("current_input")
        session_id = session.get("session_id")
        if not re.match(r"([0-9]{4}$)", user_input.strip()):
            return self.ussd_end(session_id=session_id, menu={"header": "invalid pin"})
        session["pin"] = user_input
        self.update_session(session_id, session)
        return self._confirm_pin(session=session)

    def _confirm_pin(self, session: dict):
        self.set_handler(
            session_id=session.get("session_id"), method="_confirm_pin_option"
        )
        return self.ussd_proceed(menu={"header": "Confirm pin"})

    def _confirm_pin_option(self, session: dict, **kwargs):
        user_input: str = session.get("current_input")
        pin = session.get("pin")
        session_id = session.get("session_id")
        if user_input != pin:
            return self.ussd_end(
                session_id=session_id, menu={"header": "pin does not match"}
            )
        return self._register_user(session=session)

    def _register_user(self, session: dict):
        user, address = self._save_data_locally(session)
        ng_user, ng_gp_addr, ng_user_addr = self._save_data_in_newgas(
            user_id=str(user.id), session=session
        )
        self.user_address_repository.update_by_id(
            obj_id=address.id,
            obj_in={
                "newgas_gp_address": ng_gp_addr.get("id"),
                "newgas_customer_address": ng_user_addr.get("id"),
            },
        )
        self.user_repository.update_by_id(
            obj_id=user.id, obj_in={"newgas_user": ng_user.get("id")}
        )
        menu_text = {
            "header": [
                "Registration is initiated!",
                "Onboarding is under process.",
                "Our customer care will reach out to you to finalize the process.Thank You!!",
            ]
        }
        return self.ussd_end(session_id=session.get("session_id"), menu=menu_text)

    def _save_data_locally(self, session: dict):
        user = self.user_repository.create(
            obj_in={
                "name": session.get("name"),
                "phone": session.get("phone"),
                "pin": session.get("pin"),
            }
        )
        address = self.user_address_repository.create(
            obj_in={"user_id": user.id, "address_code": session.get("address")}
        )
        return user, address

    def _save_data_in_newgas(self, user_id: str, session: dict):
        newgas_gp_address = self.newgas_service.verify_location(
            obj_data={
                "user_id": user_id,
                "phone": session.get("phone"),
                "pin": session.get("pin"),
            }
        )
        newgas_user = self.newgas_service.create_user(
            obj_data={"phone": session.get("phone"), "pin": session.get("pin")}
        )
        newgas_user_location = self.newgas_service.create_user_location(
            obj_data={
                "user_id": user_id,
                "gp_address_id": newgas_gp_address.get("id"),
                "customer_id": newgas_user.get("id"),
                "name": session.get("name"),
                "phone": session.get("phone"),
            },
        )
        return newgas_user, newgas_gp_address, newgas_user_location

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
