import json
import re
from collections import defaultdict
from typing import List, Union

from app.constants import CUSTOMER_CARE, SESSION_EXPIRATION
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

    def base_menu(self, session: dict, **kwargs):
        """Serves the base menu for back operations"""
        session_id, newgas = session.get("id"), session.get("newgas")
        session["base_option"], session["handler"] = None, "_home_option"
        self.update_session(session_id=session.get("id"), obj_in=session)
        data, _ = self.registered_user_menu(session_id, newgas)
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id)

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
    def unregistered_user_menu(self, phone_number) -> dict:
        """serves menu for unregistered users"""
        return {
            "header": f"Welcome to NewGas\nTo register, please confirm your phone number: {phone_number}.",  # noqa
            "options": ["Register"],
        }

    # noinspection PyMethodMayBeStatic
    def registered_lead_menu(self) -> dict:
        """serves menu for unregistered users"""
        return {
            "header": "Registration is initiated! Onboarding is under process. Our customer care will reach out to you to finalize the process.Thank You!!",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def registered_user_menu(self, session_id: str, newgas: dict) -> tuple:
        """serves the menu for registered users"""
        previous_order = newgas.get("previous_order")
        customer_deposits = newgas.get("deposits")
        newgas.get("active_order")
        if customer_deposits:
            if previous_order:
                if len(customer_deposits) > 1:
                    return self.registered_user_multiple_deposit(session_id)
                return self.registered_user_single_deposit(session_id)
            return self.registered_user_no_previous_order(session_id)
        return self.registered_user_no_deposit()

    # noinspection PyMethodMayBeStatic
    def registered_user_multiple_deposit(self, session_id: str) -> tuple:
        """serves the menu for registered users"""
        self.update_session(session_id, {"case": "1"})
        return {
            "header": "NewGas",
            "options": [
                "Place New Order",
                "Repeat Previous Order",
                "Check Order Status",
                "Contact Us",
            ],
        }, True

    # noinspection PyMethodMayBeStatic
    def registered_user_single_deposit(self, session_id: str) -> tuple:
        """serves the menu for registered users"""
        self.update_session(session_id, {"case": "2"})
        return {
            "header": "NewGas",
            "options": ["Repeat Previous Order", "Check Order Status", "Contact Us"],
        }, True

    # noinspection PyMethodMayBeStatic
    def registered_user_no_previous_order(self, session_id: str) -> tuple:
        """serves the menu for registered users"""
        self.update_session(session_id, {"case": "3"})
        return {
            "header": "NewGas",
            "options": ["Place New Order", "Check Order Status", "Contact Us"],
        }, True

    # noinspection PyMethodMayBeStatic
    def unverified_user_menu(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"Your onboarding is in progress. An agent will contact you soon. If no response within 24hrs, call our customer care on {CUSTOMER_CARE}. Thank You!!",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def registered_user_no_deposit(self) -> tuple:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"Welcome to Newgas\nKindly contact customer care on {CUSTOMER_CARE} to make a deposit to proceed. Thank You!!",  # noqa
        }, False

    # noinspection PyMethodMayBeStatic
    def registered_user_active_order(self, ref: str) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"New order is allowed after devliery of your current order #{ref}. Thank You!!",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def registered_user_order_details(self, order: dict, cylinders: list) -> dict:
        """serves the menu for registered but unverified users"""
        data = defaultdict(list)
        for cylinder in cylinders:
            for key, value in cylinder.items():
                data[key].append(value)
        sizes = "|".join([f"{item}kg" for item in data.get("size")])
        return {
            "header": f"Order Successfully Placed\nOrder ID: {order.get('reference')}\nStatus: {order.get('status')}\nNB: {sizes} empty cylinder(s) expected upon delivery. Thank You!",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def refill_cylinder_not_found(self, gp_address: str) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"Refill cylinder not found for address {gp_address}. Thank You!!"
        }

    # noinspection PyMethodMayBeStatic
    def dynamic_menu_option(
        self,
        session_id: str,
        header: str,
        options: List[Union[dict, str]] = None,
        back: bool = False,
    ):
        """generate the menu for dynamic options"""
        menu = []
        if options:
            for index, option in enumerate(options):
                if isinstance(option, dict):
                    menu.append(f"{index + 1}) {option.get('label').title()}")
                else:
                    menu.append(f"{index + 1}) {option.title()}")
        if back:
            menu.append("0) Back")
        return self.paginated_menu(
            session_id=session_id, menu={"header": header, "options": menu}
        )

    def message_limit(self, session_id: str, header: str, limit: int):
        """generate the menu for dynamic options"""
        msg_characters, header = "", header or ""
        word_split = header.split(" ")
        for index, word in enumerate(word_split):
            if len(msg_characters) < limit:
                msg_characters = msg_characters + word + " "
            else:
                next_characters = " ".join(word_split[index:])
                msg_characters = self.next_menu(
                    session_id=session_id,
                    menu_characters=msg_characters,
                    next_={"header": next_characters},
                )
                break
        return msg_characters.strip()

    def options_limit(self, session_id: str, header: str, options: list, limit: int):
        """generate the menu for dynamic options"""
        menu_characters = f"{header}\n" if header else ""
        for index, option in enumerate(options):
            menu = menu_characters + f"\n{option}"
            if len(menu) < limit:
                menu_characters += f"\n{option}"
            else:
                next_options = options[index:]
                menu_characters = self.next_menu(
                    session_id=session_id,
                    menu_characters=menu_characters,
                    next_={"options": next_options},
                )
                break
        return menu_characters

    def next_menu(self, session_id: str, menu_characters: str, next_: dict):
        session = self.get_session(session_id)
        if next_:
            if not bool(re.search(r"#\) Next\b", menu_characters)):
                menu_characters += "\n#) Next"
            self.update_session(
                session_id=session_id,
                obj_in={"next": {**next_, **session.get("next", {})}},
            )
        else:
            self.update_session(session_id, obj_in={"next": None})
        return menu_characters

    def paginated_menu(self, session_id: str, menu: dict):
        """generate the menu for dynamic options"""
        session = self.get_session(session_id)
        header = menu.get("header") or session.get("next", {}).get("header")
        options = menu.get("options") or session.get("next", {}).get("options") or []
        message_characters = self.message_limit(
            session_id=session_id, header=header, limit=session.get("character_limit")
        )
        paginated_menu = self.options_limit(
            session_id=session_id,
            header=message_characters,
            options=options,
            limit=session.get("character_limit"),
        )
        return paginated_menu

    def option_mapper(self, data: List[dict], data_fields: list):
        """maps the ussd options to their respective data"""
        mapper = {}
        for index, value in enumerate(data):
            mapper[str(index + 1)] = {key: value.get(key) for key in data_fields}
        return mapper

    # noinspection PyMethodMayBeStatic
    def ussd_proceed(
        self, menu: str, session_id: str, retry: bool = False, retry_msg: str = None
    ):
        """proceeds to the next prompt"""
        if retry:
            menu = f"{retry_msg}\n{menu}"
        else:
            self.replay_prompt(session_id=session_id, reset=True)
        return self.telco_ussd_service.proceed(
            menu=menu, session=self.get_session(session_id)
        )

    def ussd_end(self, menu: str, session_id: str):
        """ends the ussd flow"""
        session = self.get_session(session_id)
        self.redis_service.delete(session_id)
        return self.telco_ussd_service.end(menu=menu, session=session)

    def ussd_error(self, session_id: str, err_code: str):
        """shows an error and ends the ussd flow"""
        self.update_session(session_id, {"next": {}})
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=f"{err_code}: We're unable to process your request at the moment, please try again later.",  # noqa
        )
        return self.ussd_end(menu=menu_text, session_id=session_id)

    def ussd_retry(
        self,
        session_id: str,
        prompt: str,
        msg: str = "Invalid input, try again\n",
    ):
        """retry current menu upon invalid user input"""
        prompt, session = self.replay_prompt(session_id=session_id, prompt=prompt)
        if session.get("replay").get(prompt) > 2:
            return self.ussd_end(
                menu=self.dynamic_menu_option(
                    session_id=session_id, header="Maximum retries exceeded", back=False
                ),
                session_id=session_id,
            )
        return getattr(self, prompt)(session=session, retry=True, retry_msg=msg)

    def ussd_back(self, session_id: str, **kwargs):
        """returns the previous menu"""
        prompt = self.pop_prompt(session_id=session_id)
        if kwargs:
            kwargs["session"] = self.get_session(session_id)
            return getattr(self, prompt)(**kwargs)
        return getattr(self, prompt)()

    def ussd_next(self, session_id: str, prompt: str):
        """returns the previous menu"""
        session = self.get_session(session_id=session_id)
        next_menu = self.paginated_menu(session_id=session_id, menu=session.get("next"))
        if next_menu:
            return self.ussd_proceed(menu=next_menu, session_id=session.get("id"))
        return self.ussd_retry(session_id=session_id, prompt=prompt)

    def reset_next(self, session_id: str):
        """returns the previous menu"""
        return self.update_session(session_id, {"next": {}})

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
        self.redis_service.set(session_id, json.dumps(session), SESSION_EXPIRATION)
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
        self.redis_service.set(session_id, json.dumps(session), SESSION_EXPIRATION)
        return session

    def pop_prompt(self, session_id: str):
        """show the immediate menu"""
        session = self.get_session(session_id)
        service_prompts = session.get("service_prompts")
        prompt = service_prompts.pop(-1)
        self.redis_service.set(session_id, json.dumps(session), SESSION_EXPIRATION)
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
