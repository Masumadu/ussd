import json
from typing import List, Union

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
                session_id=session.get("id"),
                obj_in={
                    "current_input": None,
                    "handler": handler or "_home",
                    "service_prompts": [],
                    "newgas": {},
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
    # def registered_user_menu(self, session_id: str) -> dict:
    #     """serves the home menu for registered users"""
    #     if self.get_user_data(session_id=session_id).deposit:
    #         return {
    #             "header": "Welcome to NewGas,",
    #             "1": "Refill",
    #             "2": "Order Status",
    #             "3": "Account Balance",
    #             "4": "Upgrade",
    #             "5": "Contact Customer Care",
    #         }
    #     return {
    #         "header": "Welcome to NewGas,",
    #         "1": "Make Deposit",
    #         "2": "Order Status",
    #         "3": "Account Balance",
    #         "4": "Contact Customer Care",
    #     }
    def registered_user_menu(self, session_id: str) -> dict:
        """serves the home menu for registered users"""
        return {
            "header": "Welcome to NewGas,",
            "1": "Place Order",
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
    def format_menu(self, menu: dict):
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
                    menu_text += f"{value}\n\n".title()
            elif key == "info":
                menu_text += f"{value}\n\n"
            else:
                menu_text += f"{key}. {value}\n"
        return menu_text

    # noinspection PyMethodMayBeStatic
    def dynamic_menu_option(
        self,
        header: Union[str, list],
        options: List[Union[dict, str]],
        mapped_fields: list = None,
    ):
        menu, mapper = {"header": header}, {}
        mapped_fields = mapped_fields or []
        if options:
            for index, option in enumerate(options):
                if isinstance(option, dict):
                    menu[str(index + 1)] = option.get("label").title()
                    mapper[str(index + 1)] = {
                        key: option.get(key) for key in mapped_fields
                    }
                else:
                    menu[str(index + 1)] = option.title()
        # else:
        #     menu["info"] = "data not found"
        menu["0"] = "Back"
        return menu, mapper

    # noinspection PyMethodMayBeStatic
    def ussd_proceed(
        self, menu: dict, session_id: str, retry: bool = False, retry_msg: str = None
    ):
        """proceeds to the next prompt"""
        if retry:
            menu = f"{retry_msg}\n{self.format_menu(menu)}"
        else:
            self.replay_prompt(session_id=session_id, reset=True)
            menu = self.format_menu(menu)
        return self.telco_ussd_service.proceed(
            menu=menu, session=self.get_session(session_id)
        )

    def ussd_end(self, menu: dict, session_id: str):
        """ends the ussd flow"""
        session = self.get_session(session_id)
        self.redis_service.delete(session_id)
        return self.telco_ussd_service.end(menu=self.format_menu(menu), session=session)

    def ussd_error(self, session_id: str, err_code: str):
        """ends the ussd flow"""
        session = self.get_session(session_id)
        self.redis_service.delete(session_id)
        return self.telco_ussd_service.end(
            menu=self.format_menu(
                {"info": f"internal service error {err_code}, please try again."}
            ),
            session=session,
        )

    def ussd_retry(
        self,
        session_id: str,
        prompt: str,
        msg: str = "invalid input, please try again.",
    ):
        """returns the previous prompt"""
        prompt, session = self.replay_prompt(session_id=session_id, prompt=prompt)
        if session.get("replay").get(prompt) > 2:
            return self.ussd_end(
                menu={
                    "header": "the maximum number of allowed retries has been exceeded"
                },
                session_id=session_id,
            )
        return getattr(self, prompt)(session=session, retry=True, retry_msg=msg)

    def ussd_back(self, session_id: str, **kwargs):
        """returns the previous prompt"""
        prompt = self.pop_prompt(session_id=session_id)
        if kwargs:
            return getattr(self, prompt)(**kwargs)
        return getattr(self, prompt)()

    def execute(self, session_id: str, **kwargs):
        """returns the next prompt"""
        session = self.get_session(session_id=session_id)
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

    def newgas_data(self, session_id: str, obj_in: dict):
        """update the user session parameters"""
        session = self.get_session(session_id)
        new_data = {"newgas": {**session.get("newgas"), **obj_in}}
        return self.update_session(session_id, new_data)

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

    def retry_prompt(self, session_id: str, prompt: str):
        """stack the prompts shown to the user"""
        return self.update_session(session_id, {"retry_prompt": prompt})

    def replay_prompt(self, session_id: str, prompt: str = None, reset: bool = False):
        """show the immediate prompt"""
        session = self.get_session(session_id)
        if reset:
            replay = {}
        else:
            replay = {prompt: session.get("replay", {}).get(prompt, 0) + 1}
        session = self.update_session(session_id, {"replay": replay})
        return prompt, session
