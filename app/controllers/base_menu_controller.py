import json
from typing import List, Union

from app.core.service_interfaces import UssdServiceInterface
from app.services import RedisService


class BaseMenuController:
    """Handles the basic operations for successful ussd flow"""

    def __init__(
        self,
        redis_service: RedisService,
        telco_ussd_service: UssdServiceInterface = None,
    ):
        self.redis_service = redis_service
        self.telco_ussd_service = telco_ussd_service

    def start(self, **kwargs):
        """serves the appropriate menu"""
        raise NotImplementedError

    def base_menu(self, **kwargs):
        """serves the base menu"""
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
                    "newgas": session.get("newgas", {}),
                },
            )
        return None

    # noinspection PyMethodMayBeStatic
    def unregistered_user_menu(self) -> dict:
        """serves menu for unregistered users"""
        return self.dynamic_menu_option(
            header=["welcome to newgas", "simply follow the prompt to get started"],
            options=["registration"],
            back=False,
        )

    # noinspection PyMethodMayBeStatic
    def registered_user_menu(self, session_id: str) -> dict:
        """serves the menu for registered users"""
        return self.dynamic_menu_option(
            header="welcome to newgas",
            options=[
                "place order",
                "order status",
                "account balance",
                "contact customer care",
            ],
            back=False,
        )

    # noinspection PyMethodMayBeStatic
    def unverified_user_menu(self) -> dict:
        """serves the menu for registered but unverified users"""
        return self.dynamic_menu_option(
            header="your onboarding is being processed, and our agent will contact you soon. If you do not hear back within the next 24 hours, kindly reach out to customer service at (020040090)",  # noqa
            back=False,
        )

    # noinspection PyMethodMayBeStatic
    def format_menu(self, menu: dict):
        """format the ussd menu for displaying"""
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
        options: List[Union[dict, str]] = None,
        back: bool = True,
    ):
        """generate the menu for dynamic options"""
        menu = {"header": header}
        if options:
            for index, option in enumerate(options):
                if isinstance(option, dict):
                    menu[str(index + 1)] = option.get("label").title()
                else:
                    menu[str(index + 1)] = option.title()
        if back:
            menu["0"] = "Back"
        return menu

    def option_mapper(self, data: List[dict], data_fields: list):
        """maps the ussd options to their respective data"""
        mapper = {}
        for index, value in enumerate(data):
            mapper[str(index + 1)] = {key: value.get(key) for key in data_fields}
        return mapper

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
        """shows an error and ends the ussd flow"""
        menu_text = self.dynamic_menu_option(
            header=f"internal service error {err_code}, please try again.", back=False
        )
        return self.ussd_end(menu=menu_text, session_id=session_id)

    def ussd_retry(
        self,
        session_id: str,
        prompt: str,
        msg: str = "input is invalid, please try again.",
    ):
        """retry current menu upon invalid user input"""
        prompt, session = self.replay_prompt(session_id=session_id, prompt=prompt)
        if session.get("replay").get(prompt) > 2:
            return self.ussd_end(
                menu=self.dynamic_menu_option(
                    header="you have exceeded the maximum number of retries."
                ),
                session_id=session_id,
            )
        return getattr(self, prompt)(session=session, retry=True, retry_msg=msg)

    def ussd_back(self, session_id: str, **kwargs):
        """returns the previous menu"""
        prompt = self.pop_prompt(session_id=session_id)
        if kwargs:
            return getattr(self, prompt)(**kwargs)
        return getattr(self, prompt)()

    def execute(self, session_id: str, **kwargs):
        """returns the appropriate menu"""
        session = self.get_session(session_id=session_id)
        return getattr(self, session.get("handler"))(session=session, **kwargs)

    def get_session(self, session_id: str):
        """returns the user session"""
        return json.loads(self.redis_service.get(session_id))

    def set_handler(self, session_id: str, method: str):
        """set the handler to process the user next request"""
        return self.update_session(session_id=session_id, obj_in={"handler": method})

    def update_session(self, session_id: str, obj_in: dict):
        """update the user session parameters"""
        session = self.get_session(session_id)
        for field in obj_in:
            session[field] = obj_in.get(field)
        self.redis_service.set(session_id, json.dumps(session))
        return session

    def newgas_data(self, session_id: str, obj_in: dict):
        """update the user session newgas data"""
        session = self.get_session(session_id)
        new_data = {"newgas": {**session.get("newgas"), **obj_in}}
        return self.update_session(session_id, new_data)

    def stack_prompt(self, session_id: str, prompt: str):
        """stack the menu shown to the user"""
        session = self.get_session(session_id)
        service_prompts = session.get("service_prompts")
        if prompt not in service_prompts:
            service_prompts.append(prompt)
        self.redis_service.set(session_id, json.dumps(session))
        return session

    def pop_prompt(self, session_id: str):
        """show the immediate menu"""
        session = self.get_session(session_id)
        service_prompts = session.get("service_prompts")
        prompt = service_prompts.pop(-1)
        self.redis_service.set(session_id, json.dumps(session))
        return prompt

    def replay_prompt(self, session_id: str, prompt: str = None, reset: bool = False):
        """redisplay the current menu shown to the user"""
        session = self.get_session(session_id)
        if reset:
            replay = {}
        else:
            replay = {prompt: session.get("replay", {}).get(prompt, 0) + 1}
        session = self.update_session(session_id, {"replay": replay})
        return prompt, session
