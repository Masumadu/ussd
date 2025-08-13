import json
import re
from collections import defaultdict
from typing import List, Union

from app.constants import (
    CUSTOMER_CARE,
    CUSTOMER_CARE_HOURS,
    SESSION_EXPIRATION,
)
from app.core.service_interfaces import UssdServiceInterface
from app.services import RedisService
from config import settings


class BaseMenuController:
    """Handles the basic operations for successful ussd flow"""

    def __init__(
        self,
        redis_service: RedisService,
        telco_ussd_service: UssdServiceInterface = None,
    ):
        self.redis_service = redis_service
        self.telco_ussd_service = telco_ussd_service
        self.test_numbers = settings.test_numbers.split("|")

    async def start(self, **kwargs):
        """serves the appropriate menu"""
        raise NotImplementedError

    async def base_menu(self, session: dict, **kwargs):
        """Serves the base menu for back operations"""
        session_id, newgas = session.get("id"), session.get("newgas")
        session["base_option"], session["handler"] = None, "_home_option"
        self.update_session(session_id=session.get("id"), obj_in=session)
        msg, _ = self.registered_user_menu(session_id, newgas)
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=msg.get("header"),
            options=msg.get("options"),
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

    def add_dev_features(self, session: dict, options: list):
        features = ["Make Payment"]
        if session.get("phone") in self.test_numbers:
            options.extend(features)
        return options

    # noinspection PyMethodMayBeStatic
    def unregistered_user_menu(self, phone_number) -> dict:
        """serves menu for unregistered users"""
        return {
            "header": f"Welcome to Newgas!\nPlease confirm your phone number to get started: +{phone_number}.",  # noqa
            "options": ["Confirm"],
        }

    # noinspection PyMethodMayBeStatic
    def registered_user_menu(self, session_id: str, newgas: dict) -> tuple:
        """serves the menu for registered users"""
        previous_order = newgas.get("previous_order")
        customer_deposits = newgas.get("deposits")
        if customer_deposits:
            if previous_order and len(previous_order.get("product")) < 4:
                if len(customer_deposits) > 1:
                    return self.multiple_deposit(session_id)
                return self.single_deposit(session_id)
            return self.no_previous_order(session_id)
        return self.no_deposit()

    # noinspection PyMethodMayBeStatic
    def multiple_deposit(self, session_id: str) -> tuple:
        """serves the menu for registered users"""
        session: dict = self.update_session(session_id, {"case": "1"})
        options: list = self.add_dev_features(
            session=session,
            options=["New Order", "Repeat Order", "Order Status", "Contact Us"],
        )
        return {"header": "Menu", "options": options}, True

    # noinspection PyMethodMayBeStatic
    def single_deposit(self, session_id: str) -> tuple:
        """serves the menu for registered users"""
        session: dict = self.update_session(session_id, {"case": "2"})
        options: list = self.add_dev_features(
            session=session, options=["Repeat Order", "Order Status", "Contact Us"]
        )
        return {"header": "Menu", "options": options}, True

    # noinspection PyMethodMayBeStatic
    def no_previous_order(self, session_id: str) -> tuple:
        """serves the menu for registered users"""
        session: dict = self.update_session(session_id, {"case": "3"})
        options: list = self.add_dev_features(
            session=session, options=["New Order", "Order Status", "Contact Us"]
        )
        return {"header": "Menu", "options": options}, True

    # noinspection PyMethodMayBeStatic
    def unverified(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"Onboarding in progress. An agent will call shortly. If no call within 24hrs, please call {CUSTOMER_CARE} {CUSTOMER_CARE_HOURS}.",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def no_deposit(self) -> tuple:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"No deposit found. Please call {CUSTOMER_CARE} {CUSTOMER_CARE_HOURS} to make a deposit and complete your order. Thank you.",  # noqa
        }, False

    # noinspection PyMethodMayBeStatic
    def active_order(self, ref: str) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"Please wait for the delivery of order #{ref} before placing a new one. Thank you.",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def order_status(self, order: dict, cylinders: list) -> dict:
        """serves the menu for registered but unverified users"""
        data = defaultdict(list)
        for cylinder in cylinders:
            for key, value in cylinder.items():
                data[key].append(value)
        sizes = ",".join([f"{item}kg" for item in data.get("size")])
        return {
            "header": f"Confirmed Order\nID: {order.get('reference')}\nStatus: {order.get('status')}\nNB: Please provide {sizes} empty cylinder(s) upon delivery.",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def cylinder_not_found(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"No cylinder found. Please call {CUSTOMER_CARE} {CUSTOMER_CARE_HOURS} to place your order. Thank you."  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def customer_support(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"Thank you for contacting customer care. For assistance, please call {CUSTOMER_CARE} {CUSTOMER_CARE_HOURS}.",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def deposit_cylinder_not_found(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"Cylinder for your deposit not available at the moment. Please call {CUSTOMER_CARE} to place your order or check back later. Thank You.",  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def multiple_cylinder(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {"header": "Choose Cylinder:"}

    # noinspection PyMethodMayBeStatic
    def no_active_order(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {"header": "No active order found. Please place a new order. Thank You."}

    # noinspection PyMethodMayBeStatic
    def multiple_address(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {"header": "Welcome to Newgas!\nPlease choose delivery address:"}

    # noinspection PyMethodMayBeStatic
    def multiple_payment_numbers(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {"header": "Choose your payment number:"}

    # noinspection PyMethodMayBeStatic
    def outstanding_confirmation(self, order: dict) -> dict:
        data = defaultdict(list)
        products = order.get("products")
        for product in products:
            for key, value in product.items():
                data[key].append(value)
        sizes = ",".join([f"{item}kg" for item in data.get("size")])
        return {
            "header": f"Confirm Payment\nOrder: {order.get('reference')}\nAmount: GHS {order.get('amount')}\nNB: Please provide {sizes} empty cylinder(s) upon delivery.",  # noqa
            "options": ["Yes", "No"],
        }

    # noinspection PyMethodMayBeStatic
    def multiple_outstanding(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {"header": "Choose order to pay for"}

    # noinspection PyMethodMayBeStatic
    def no_outstanding_order(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {"header": "You dont have any outstanding payment."}

    # noinspection PyMethodMayBeStatic
    def payment_option(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {"header": "Select payment option", "options": ["Self", "Other"]}

    # noinspection PyMethodMayBeStatic
    def payment_number(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {"header": "Input number"}

    # noinspection PyMethodMayBeStatic
    def payment_initiation(self, order: dict) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"A payment of GHS {order.get('amount')} has been initiated. Kindly wait for the prompt."  # noqa
        }

    # noinspection PyMethodMayBeStatic
    def dynamic_menu_option(
        self,
        session_id: str,
        header: str,
        options: List[Union[dict, str]] = None,
        back: bool = False,
        transform: bool = True,
    ):
        """generate the menu for dynamic options"""
        menu, options = [], options or []
        for index, option in enumerate(options):
            label = option.get("label") if isinstance(option, dict) else option
            menu.append(f"{index + 1}) {label.title() if transform else label}")
        menu.append("0) Back") if back else menu
        return self.paginated_menu(
            session_id=session_id, menu={"header": header, "options": menu}
        )

    def message_limit(self, session_id: str, header: str, limit: int):
        """generate the menu for dynamic options"""
        msg_characters, header = "", header or ""
        word_split = header.split(" ")
        for index, word in enumerate(word_split):
            new_message = msg_characters + word
            if len(new_message) <= limit:
                msg_characters = f"{new_message} "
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
                obj_in={"next": {**session.get("next", {}), **next_}},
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

    # noinspection PyMethodMayBeStatic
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

    def ussd_error(self, session_id: str):
        """shows an error and ends the ussd flow"""
        self.update_session(session_id, {"next": {}})
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=f"Sorry, we can't process your request right now, please try again later or call {CUSTOMER_CARE} {CUSTOMER_CARE_HOURS} for support.",  # noqa
        )
        return self.ussd_end(menu=menu_text, session_id=session_id)

    async def ussd_retry(
        self,
        session_id: str,
        prompt: str,
        msg: str = "Invalid selection. Please try again.\n",
    ):
        """retry current menu upon invalid user input"""
        prompt, session = self.replay_prompt(session_id=session_id, prompt=prompt)
        if session.get("replay").get(prompt) > 2:
            return self.ussd_end(
                menu=self.dynamic_menu_option(
                    session_id=session_id,
                    header="Maximum retries exceeded.",
                    back=False,
                ),
                session_id=session_id,
            )
        return await getattr(self, prompt)(session=session, retry=True, retry_msg=msg)

    async def ussd_back(self, session_id: str, **kwargs):
        """returns the previous menu"""
        prompt = self.pop_prompt(session_id=session_id)
        if kwargs:
            kwargs["session"] = self.get_session(session_id)
            return await getattr(self, prompt)(**kwargs)
        return await getattr(self, prompt)()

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

    async def execute(self, session_id: str, **kwargs):
        """returns the appropriate menu"""
        session = self.get_session(session_id=session_id)
        return await getattr(self, session.get("handler"))(session=session, **kwargs)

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
        new_data = {"newgas": {**session.get("newgas", {}), **obj_in}}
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
