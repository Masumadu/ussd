import json

from fastapi import Response

from app.enums import TelcoEnum
from app.models import UserModel
from app.services import RedisService


class BaseMenu:
    def __init__(
        self,
        redis_service: RedisService,
        telco: TelcoEnum = None,
    ):
        self.redis_service = redis_service
        self.telco = telco

    # noinspection PyMethodMayBeStatic
    def get_user_data(self, session_id: str) -> UserModel:
        """return user data"""
        session = self.get_session(session_id)
        return UserModel.query_by_phone(phone=session.get("phone"))

    # noinspection PyMethodMayBeStatic
    def unregistered_user_menu(self):
        """serves the home menu unregistered users"""
        return {
            "header": ["Welcome to NewGas", "Simply follow the prompt to get started"],
            "1": "Registration",
        }

    # noinspection PyMethodMayBeStatic
    def registered_user_menu(self, session_id: str):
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
    def unverified_user_menu(self):
        """serves the home menu for registered but unverified users"""
        return {
            "header": "Your onboarding is currently under process and our onboarding Agent will contact you shortly. Kindly contact customer service (020040090) if you don't receive a response within next 24 hours."  # noqa
        }

    def init_flow(self, session: dict, handler):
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
    def ussd_proceed(self, menu_text):
        """proceeds to the next prompt"""
        menu_text = f"CON {menu_text}"
        response = Response(menu_text, 200)
        response.headers["Content-Type"] = "text/plain"
        return response

    def ussd_end(self, menu_text, session_id):
        """ends the ussd flow"""
        self.redis_service.delete(session_id)
        menu_text = f"END {menu_text}"
        response = Response(menu_text, 200)
        response.headers["Content-Type"] = "text/plain"
        return response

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

    # noinspection PyMethodMayBeStatic
    def africa_talking_menu_text(self, menu: dict):
        menu_text = ""
        for key, value in menu.items():
            if key == "header":
                if isinstance(value, list):
                    for index, data in enumerate(value):
                        if index == len(value) - 1:
                            menu_text += f"{data}\n\n"
                        else:
                            menu_text += f"{data}\n"
                else:
                    menu_text += f"{value}\n\n"
            else:
                menu_text += f"{key}. {value}\n"
        return menu_text

    def generate_menu_text(self, telco: TelcoEnum, menu: dict):
        if telco == TelcoEnum.africa_talking:
            return self.africa_talking_menu_text(menu)
        return "invalid telco"
