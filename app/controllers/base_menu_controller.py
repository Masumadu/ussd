import json

from app.core.service_interfaces import UssdServiceInterface
from app.models import UserModel
from app.services import RedisService


class BaseMenuController:
    def __init__(
        self,
        redis_service: RedisService,
        telco_ussd_service: UssdServiceInterface = None,
    ):
        self.redis_service = redis_service
        self.telco_ussd_service = telco_ussd_service

    def start(self, **kwargs):
        """start the ussd flow"""
        raise NotImplementedError

    def base_menu(self, **kwargs):
        """returns the base menu"""
        raise NotImplementedError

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
    def unregistered_user_menu(self) -> dict:
        """serves the home menu unregistered users"""
        return {
            "header": ["Welcome to NewGas", "Simply follow the prompt to get started"],
            "1": "Registration",
        }

    # noinspection PyMethodMayBeStatic
    def registered_user_menu(self, session_id: str) -> dict:
        """serves the home menu for registered users"""
        if self.get_user_data(session_id=session_id).deposit:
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

    # noinspection PyMethodMayBeStatic
    def ussd_proceed(self, menu: dict):
        """proceeds to the next prompt"""
        return self.telco_ussd_service.proceed(
            menu=self.telco_ussd_service.format_menu(menu)
        )

    def ussd_end(self, menu: dict, session_id: str):
        """ends the ussd flow"""
        self.redis_service.delete(session_id)
        return self.telco_ussd_service.end(
            menu=self.telco_ussd_service.format_menu(menu)
        )

    def ussd_error(self, session_id: str):
        """ends the ussd flow"""
        self.redis_service.delete(session_id)
        return self.telco_ussd_service.end(
            menu=self.telco_ussd_service.format_menu(
                {"header": "service unavailable, please try again later"}
            )
        )

    def ussd_back(self, session_id: str, **kwargs):
        """returns the previous prompt"""
        prompt = self.pop_prompt(session_id=session_id)
        if kwargs:
            return getattr(self, prompt)(**kwargs)
        return getattr(self, prompt)()

    def execute(self, **kwargs):
        """returns the next prompt"""
        session = self.get_session(session_id=kwargs.get("session_id"))
        return getattr(self, session.get("handler"))(session=session, **kwargs)

    # noinspection PyMethodMayBeStatic
    def get_user_data(self, session_id: str) -> UserModel:
        """return user data"""
        session = self.get_session(session_id)
        return UserModel.query_by_phone(phone=session.get("phone"))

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
