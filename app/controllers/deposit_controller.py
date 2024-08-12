from app.core.service_interfaces import UssdServiceInterface
from app.repositories import UserRepository
from app.services import RedisService

from .payment_controller import PaymentController


class DepositController(PaymentController):
    """Serves deposit callbacks"""

    def __init__(self, user_repository: UserRepository, redis_service: RedisService):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        self.update_session(session_id=session.get("id"), obj_in=session)
        return self.ussd_proceed(
            session_id=session.get("phone"),
            menu=self.registered_user_menu(session_id=session.get("id")),
        )

    def _home(self, session: dict, **kwargs):
        self.stack_prompt(session_id=session.get("id"), prompt="base_menu")
        self.set_handler(session_id=session.get("id"), method="_home_option")
        menu_text = {
            "header": "Select your preferred deposit:",
            "1": "Cash Deposit",
            "2": "Cylinder Deposit",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._cash_deposit(session=session)
        elif selected_option == "2":
            return self._cylinder_deposit(session=session)
        elif selected_option == "0":
            self.set_handler(session_id=session_id, method="_home")
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _cylinder_deposit(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_home")
        self.set_handler(session_id=session_id, method="_cylinder_deposit_option")
        menu_text = {
            "header": "Select your preferred cylinder size to use as deposit:",
            "1": "3kg to 5.99kg steel",
            "2": "6kg to 11.99kg steel",
            "3": "6kg to 11.99 composite",
            "4": "12kg steel and above",
            "5": "12kg composite and above",
            "6": "50kg composite",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cylinder_deposit_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        cylinders = ["1", "2", "3", "4", "5", "6"]
        if selected_option in cylinders:
            return self._address(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_cash_deposit")

    def _cash_deposit(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_home")
        self.set_handler(session_id=session_id, method="_cash_deposit_option")
        menu_text = {
            "header": "Cash deposit is the monetary value paid for the cylinder. Select your preferred cylinder size.",  # noqa
            "1": "3kg steel",
            "2": "6kg steel",
            "3": "12kg steel",
            "4": "50kg steel",
            "5": "6kg composite",
            "6": "12kg composite",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cash_deposit_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        cylinders = ["1", "2", "3", "4", "5", "6"]
        if selected_option in cylinders:
            return self._address(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_cash_deposit")

    def _address(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_cash_deposit")
        self.set_handler(session_id=session_id, method="_address_option")
        menu_text = {
            "header": "Select your preferred delivery location.",  # noqa
            "1": "GK-90909-7899 - Osu",
            "2": "AG-90909-7699 - Agbogba",
            "3": "MD-1234-7899 - Madina",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _address_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        cylinders = ["1", "2", "3"]
        if selected_option in cylinders:
            return self._preferred_delivery(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_address")

    def _preferred_delivery(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_address")
        self.set_handler(session_id=session_id, method="_preferred_delivery_option")
        menu_text = {
            "header": "Chose your preferred delivery option",
            "1": "Regular Delivery",
            "2": "Express Delivery",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _preferred_delivery_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._regular_delivery(session=session)
        elif selected_option == "2":
            return self._express_delivery(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_preferred_delivery")

    def _regular_delivery(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_preferred_delivery")
        self.set_handler(session_id=session_id, method="_regular_delivery_option")
        menu_text = {
            "header": "Please select a time slot",
            "1": "8:00 AM - 11:00 PM",
            "2": "12:00 PM - 3:00 PM",
            "3": "4:00 PM - 7:00 PM",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _regular_delivery_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option in ["1", "2", "3"]:
            return self._deposit_confirmation(session, prompt="_regular_delivery")
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_regular_delivery")

    def _express_delivery(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_preferred_delivery")
        self.set_handler(session_id=session_id, method="_express_delivery_option")
        menu_text = {
            "header": [
                "To be delivered within 2 hours of placing the order at an extra cost!"
            ],
            "1": "Confirm",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _express_delivery_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._deposit_confirmation(session, prompt="_express_delivery")
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_express_delivery")

    def _deposit_confirmation(self, session, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt=kwargs.pop("prompt"))
        self.set_handler(session_id=session_id, method="_deposit_confirmation_option")
        menu_text = {
            "header": [
                "Deposit Cost: 6KG Steel | GHS 100",
                "Gas Cost: GHS 57",
                "Delivery Charge: GHS 20",
                "Total Cost: GHS 177",
            ],
            "1": "Confirm Order",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _deposit_confirmation_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(
                session_id=session_id, prompt=session.get("service_prompts")[-1]
            )
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(
                session_id=session_id, prompt="_deposit_confirmation"
            )
