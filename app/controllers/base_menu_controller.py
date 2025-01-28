import json
from typing import List, Union

from app.constants import MENU_PER_PROMPT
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
            header=["Welcome to NewGas", "Please select an option to get started"],
            options=["Registration"],
            back=False,
        )

    # noinspection PyMethodMayBeStatic
    def registered_user_menu(self, session_id: str) -> dict:
        """serves the menu for registered users"""
        return self.dynamic_menu_option(
            header=["Welcome to NewGas"],
            options=["Place Order", "Order Status", "Contact Us"],
            back=False,
        )

    # noinspection PyMethodMayBeStatic
    def unverified_user_menu(self) -> dict:
        """serves the menu for registered but unverified users"""
        return self.dynamic_menu_option(
            header=[
                "Your onboarding is underway and an agent will reach",
                "out shortly. Kindly contact our customer care",
                "(+233556070809) if there's no response within the",
                "next 24 hours",
            ],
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
                    menu_text += f"{value}\n\n"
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

    # noinspection PyMethodMayBeStatic
    def paginated_menu(self, session_id: str, menu: dict):
        """generate the menu for dynamic options"""

        menu = menu or {}
        if len(menu) - 1 > MENU_PER_PROMPT:
            paginated_menu = dict(list(menu.items())[:MENU_PER_PROMPT])
            paginated_menu["#"] = "Next"
            next_ = dict(list(menu.items())[MENU_PER_PROMPT:])
            self.update_session(session_id=session_id, obj_in={"next": next_})
            return paginated_menu
        self.update_session(session_id=session_id, obj_in={"next": None})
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
            header=f"An internal error {err_code} has occurred, please try again.",
            back=False,
        )
        return self.ussd_end(menu=menu_text, session_id=session_id)

    def ussd_retry(
        self,
        session_id: str,
        prompt: str,
        msg: str = "Invalid input, please try again.",
    ):
        """retry current menu upon invalid user input"""
        prompt, session = self.replay_prompt(session_id=session_id, prompt=prompt)
        if session.get("replay").get(prompt) > 2:
            return self.ussd_end(
                menu=self.dynamic_menu_option(
                    header="Maximum retries exceeded", back=False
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

    def ussd_next(self, session_id: str, prompt: str):
        """returns the previous menu"""
        session = self.get_session(session_id=session_id)
        next_menu = self.paginated_menu(session_id=session_id, menu=session.get("next"))
        if next_menu:
            return self.ussd_proceed(menu=next_menu, session_id=session.get("id"))
        return self.ussd_retry(session_id=session_id, prompt=prompt)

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
