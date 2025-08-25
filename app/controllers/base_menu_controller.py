import json
import re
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
        """serves the appropriate menu for the operation"""
        raise NotImplementedError

    async def base_menu(self, session: dict, **kwargs):
        """Serves the base menu"""
        session_id = session.get("id")
        newgas = session.get("newgas")
        session.update({"base_option": None, "handler": "_home_option"})
        self.update_session(session_id=session_id, obj_in=session)
        msg, _ = self.registered_user_menu(session_id, newgas)
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=msg.get("header"), options=msg.get("options")
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id)

    def init_flow(self, session: dict, handler: str) -> None:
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

    def add_dev_features(self, session: dict, options: list) -> list:
        """Add development features to test numbers menu."""
        dev_features = ["Make Payment"]
        if session.get("phone") in self.test_numbers:
            options.extend(dev_features)
        return options

    # noinspection PyMethodMayBeStatic
    def unregistered_user_menu(self, phone_number: str) -> dict:
        """serves menu for unregistered users"""
        return {
            "header": f"""
            Welcome to Newgas!\n
            Please confirm your phone number to get started: +{phone_number}.
            """,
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
    def multiple_deposit(self, session_id: str) -> tuple[dict, bool]:
        """serves the menu for registered users with multiple deposit"""
        session = self.update_session(session_id, {"case": "1"})
        options = self.add_dev_features(
            session=session,
            options=["New Order", "Repeat Order", "Order Status", "Contact Us"],
        )
        return {"header": "Menu", "options": options}, True

    # noinspection PyMethodMayBeStatic
    def single_deposit(self, session_id: str) -> tuple[dict, bool]:
        """serves the menu for registered users with single deposit"""
        session: dict = self.update_session(session_id, {"case": "2"})
        options: list = self.add_dev_features(
            session=session, options=["Repeat Order", "Order Status", "Contact Us"]
        )
        return {"header": "Menu", "options": options}, True

    # noinspection PyMethodMayBeStatic
    def no_previous_order(self, session_id: str) -> tuple[dict, bool]:
        """serves the menu for registered users with no previous order"""
        session: dict = self.update_session(session_id, {"case": "3"})
        options: list = self.add_dev_features(
            session=session, options=["New Order", "Order Status", "Contact Us"]
        )
        return {"header": "Menu", "options": options}, True

    # noinspection PyMethodMayBeStatic
    def unverified(self) -> dict:
        """serves the menu for registered but unverified users"""
        return {
            "header": f"""
            Onboarding in progress. An agent will call shortly.
            If no call within 24hrs, please call {CUSTOMER_CARE}
            {CUSTOMER_CARE_HOURS}.
            """
        }

    # noinspection PyMethodMayBeStatic
    def no_deposit(self) -> tuple[dict, bool]:
        """serves the menu for registered users with no deposit"""
        return (
            {
                "header": f"""
            No deposit found. Please call {CUSTOMER_CARE}
            {CUSTOMER_CARE_HOURS} to make a deposit and complete
            your order. Thank you."""
            },
            False,
        )

    # noinspection PyMethodMayBeStatic
    def active_order(self, ref: str) -> dict:
        """serves the menu for registered users with pending order"""
        return {
            "header": f"""
            Please wait for the delivery of order #{ref} before
            placing a new one. Thank you."""
        }

    # noinspection PyMethodMayBeStatic
    def order_status(self, order: dict, cylinders: list[dict]) -> dict:
        """serves the menu for order status"""
        sizes = ",".join(f"{c.get('size')}kg" for c in cylinders if c.get("size"))
        return {
            "header": f"""
            Confirmed Order\n
            ID: {order.get('reference')}\n
            Status: {order.get('status')}\n
            NB: Please provide {sizes} empty cylinder(s) upon delivery.
            """
        }

    # noinspection PyMethodMayBeStatic
    def cylinder_not_found(self) -> dict:
        """serves the menu for registered users with no cylinders"""
        return {
            "header": f"""
            No cylinder found. Please call {CUSTOMER_CARE}
            {CUSTOMER_CARE_HOURS} to place your order. Thank you.
            """
        }

    # noinspection PyMethodMayBeStatic
    def customer_support(self) -> dict:
        """serves the menu for customer support"""
        return {
            "header": f"""
            Thank you for contacting customer care. For assistance,
            please call {CUSTOMER_CARE} {CUSTOMER_CARE_HOURS}.
            """
        }

    # noinspection PyMethodMayBeStatic
    def deposit_cylinder_not_found(self) -> dict:
        """serves the menu for registered users with cylinders not in business model"""
        return {
            "header": f"""
            Cylinder for your deposit not available at the moment.
            Please call {CUSTOMER_CARE} to place your order or check
            back later. Thank You.
            """
        }

    # noinspection PyMethodMayBeStatic
    def multiple_cylinder(self) -> dict:
        """serves the menu for registered users with multiple cylinders"""
        return {"header": "Choose Cylinder:"}

    # noinspection PyMethodMayBeStatic
    def no_active_order(self) -> dict:
        """serves the menu for registered users with no active order"""
        return {"header": "No active order found. Please place a new order. Thank You."}

    # noinspection PyMethodMayBeStatic
    def multiple_address(self) -> dict:
        """serves the menu for registered users with multiple address"""
        return {"header": "Welcome to Newgas!\nPlease choose delivery address:"}

    # noinspection PyMethodMayBeStatic
    def multiple_payment_numbers(self) -> dict:
        """serves the menu for registered users with multiple payment numbers"""
        return {"header": "Choose your payment number:"}

    # noinspection PyMethodMayBeStatic
    def outstanding_confirmation(self, order: dict) -> dict:
        """Generate confirmation menu for outstanding payment orders."""
        products = order.get("products")
        sizes = ",".join(f"{p.get('size')}kg" for p in products if p.get("size"))
        return {
            "header": f"""
            Confirm Payment\n
            Order: {order.get('reference')}\n
            Amount: GHS {order.get('amount')}\n
            NB: Please provide {sizes} empty cylinder(s) upon delivery.
            """,
            "options": ["Yes", "No"],
        }

    # noinspection PyMethodMayBeStatic
    def multiple_outstanding(self) -> dict:
        """serves the menu for registered users with multiple outstanding orders"""
        return {"header": "Choose order to pay for"}

    # noinspection PyMethodMayBeStatic
    def no_outstanding_order(self) -> dict:
        """serves the menu for registered user with no outstanding orders"""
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
            "header": f"""
            Payment of GHS {order.get('amount')} has been initiated.
            Kindly wait for the prompt to authorize the transaction.
            """
        }

    # noinspection PyMethodMayBeStatic
    def format_option(self, option: Union[dict, str], transform: bool) -> str:
        label = option.get("label") if isinstance(option, dict) else option
        return label.title() if transform else label

    # noinspection PyMethodMayBeStatic
    def dynamic_menu_option(
        self,
        session_id: str,
        header: str,
        options: List[Union[dict, str]] = None,
        back: bool = False,
        transform: bool = True,
    ) -> str:
        """generate a dynamic menu with optional back menu"""
        options = options or []
        menu_items = [
            f"{i}) {self.format_option(option, transform)}"
            for i, option in enumerate(options, start=1)
        ]
        if back:
            menu_items.append("0) Back")
        return self.paginated_menu(
            session_id=session_id, menu={"header": header, "options": menu_items}
        )

    def message_limit(self, session_id: str, header: str, limit: int) -> str:
        """generate the header truncated to the character limit"""
        msg_characters = ""
        header = header or ""
        word_split = header.split()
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

    def options_limit(
        self, session_id: str, header: str, options: list, limit: int
    ) -> str:
        """generate the options truncated to the character limit"""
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

    def next_menu(self, session_id: str, menu_characters: str, next_: dict) -> str:
        """add next menu to allow access to truncated menus"""
        session = self.get_session(session_id)
        if next_:
            if not re.search(r"#\) Next\b", menu_characters):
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
            header=f"""
            Sorry, we can't process your request right now,
            please try again later or call {CUSTOMER_CARE}
            {CUSTOMER_CARE_HOURS} for support.
            """,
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
