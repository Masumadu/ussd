import json

from app.enums import TelcoEnum
from app.models import UserModel
from app.services import RedisService

from .menu_serializer_controller import MenuSerializerController


class BaseMenuController(MenuSerializerController):
    def __init__(
        self,
        redis_service: RedisService,
        telco: TelcoEnum = None,
    ):
        self.redis_service = redis_service
        self.telco = telco
        super().__init__(redis_service)

    # noinspection PyMethodMayBeStatic
    def get_user_data(self, session_id: str) -> UserModel:
        """return user data"""
        session = self.get_session(session_id)
        return UserModel.query_by_phone(phone=session.get("phone"))

    # noinspection PyMethodMayBeStatic
    def unregistered_user_menu(self) -> dict:
        """serves the home menu unregistered users"""
        return {
            "header": ["Welcome to NewGas", "Simply follow the prompt to get started"],
            "1": "Registration",
        }

    # noinspection PyMethodMayBeStatic
    def registered_user_menu(self, session_id: str) -> dict:
        """serves the home menu for registered users"""
        if self.get_user_data(session_id=session_id).is_deposit:
            return {
                "header": "Welcome to NewGas,",
                "1": "Refill",
                "2": "Order Status",
                "3": "Account Balance",
                "4": "Upgrade",
                "5": "Contact Customer Care",
            }
        return {
            "header": "Welcome to NewGas,",
            "1": "Make Deposit",
            "2": "Order Status",
            "3": "Account Balance",
            "4": "Contact Customer Care",
        }

    # noinspection PyMethodMayBeStatic
    def unverified_user_menu(self) -> dict:
        """serves the home menu for registered but unverified users"""
        return {
            "header": "Your onboarding is currently under process and our onboarding Agent will contact you shortly. Kindly contact customer service (020040090) if you don't receive a response within next 24 hours."  # noqa
        }

    def init_flow(self, session: dict, handler) -> None:
        """initialize the flow for all ussd process"""
        if not session.get("handler"):
            return self.update_session(
                session_id=session.get("session_id"),
                obj_in={
                    "current_input": None,
                    "handler": handler,
                    "service_prompts": [],
                },
            )
        return None

    # noinspection PyMethodMayBeStatic
    def ussd_proceed(self, telco: TelcoEnum, menu: dict):
        """proceeds to the next prompt"""
        if telco == TelcoEnum.africa_talking:
            return self.africa_talking_ussd_proceed(
                menu_text=self.africa_talking_menu_text(menu)
            )
        raise Exception("invalid telco")

    def ussd_end(self, telco: TelcoEnum, menu: dict, session_id: str):
        """ends the ussd flow"""
        if telco == TelcoEnum.africa_talking:
            return self.africa_talking_ussd_end(
                menu_text=self.africa_talking_menu_text(menu), session_id=session_id
            )
        raise Exception("invalid telco")

    def ussd_back(self, session_id: str, **kwargs):
        """returns the previous prompt"""
        prompt = self.pop_prompt(session_id=session_id)
        if kwargs:
            return getattr(self, prompt)(**kwargs)
        return getattr(self, prompt)()

    def start(self, **kwargs):
        """start the ussd flow"""
        raise NotImplementedError

    def base_menu(self, **kwargs):
        """returns the base menu"""
        raise NotImplementedError

    def execute(self, **kwargs):
        """returns the next prompt"""
        session = self.get_session(session_id=kwargs.get("session_id"))
        return getattr(self, session.get("handler"))(session=session, **kwargs)

    def get_session(self, session_id: str):
        """returns the user session"""
        return json.loads(self.redis_service.get(session_id))

    def set_handler(self, session_id: str, method: str):
        """set the handler to process the prompt"""
        return self.update_session(session_id=session_id, obj_in={"handler": method})

    def update_session(self, session_id: str, obj_in: dict):
        """update the user session parameters"""
        session = self.get_session(session_id)
        for field in obj_in:
            session[field] = obj_in.get(field)
        self.redis_service.set(session_id, json.dumps(session))
        return session

    def stack_prompt(self, session_id: str, prompt: str):
        """stack the prompts shown to the user"""
        session = self.get_session(session_id)
        service_prompts = session.get("service_prompts")
        if prompt not in service_prompts:
            service_prompts.append(prompt)
        self.redis_service.set(session_id, json.dumps(session))
        return session

    def pop_prompt(self, session_id: str):
        """show the immediate prompt"""
        session = self.get_session(session_id)
        service_prompts = session.get("service_prompts")
        prompt = service_prompts.pop(-1)
        self.redis_service.set(session_id, json.dumps(session))
        return prompt
