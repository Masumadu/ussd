from app.enums import TelcoEnum
from app.repositories import UserRepository
from app.services import RedisService

from .payment_controller import PaymentController


class DepositController(PaymentController):
    """Serves deposit callbacks"""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_service: RedisService,
    ):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, session_id: str, telco: TelcoEnum):
        session = self.get_session(session_id=session_id)
        self.telco = telco
        self.init_flow(session=session, handler=session.get("handler") or "_home")
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        self.update_session(session_id=session.get("session_id"), obj_in=session)
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(
                telco=self.telco,
                menu=self.registered_user_menu(session_id=session.get("session_id")),
            )
        )

    def _home(self, session: dict, **kwargs):
        self.stack_prompt(session_id=session.get("session_id"), prompt="base_menu")
        self.set_handler(session_id=session.get("session_id"), method="_home_option")
        menu_text = {
            "header": "Select your preferred deposit:",
            "1": "Cash Deposit",
            "2": "Cylinder Deposit",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _home_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            return self._cash_deposit(session=session)
        elif selected_option == "2":
            return self._cylinder_deposit(session=session)
        elif selected_option == "0":
            self.set_handler(session_id=session_id, method="_home")
            return self.ussd_back(session_id, session=session)
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "invalid input"}
            ),
        )

    def _cylinder_deposit(self, session: dict):
        session_id = session.get("session_id")
        menu_text = {
            "header": [
                "Make Deposit Initiated!\n",
                "Cylinder deposit is under process.",
                "Our customer care will reach out to finalize the exchange process. Thank You",
            ]
        }
        return self.ussd_end(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text),
            session_id=session_id,
        )

    def _cash_deposit(self, session: dict):
        session_id = session.get("session_id")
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
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _cash_deposit_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        cylinders = ["1", "2", "3", "4", "5", "6"]
        if selected_option in cylinders:
            return self._preferred_delivery(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(
                    telco=self.telco, menu={"header": "invalid input"}
                ),
            )

    def _preferred_delivery(self, session: dict):
        session_id = session.get("session_id")
        self.stack_prompt(session_id=session_id, prompt="_cash_deposit")
        self.set_handler(session_id=session_id, method="_preferred_delivery_option")
        menu_text = {
            "header": "Chose your preferred delivery option",
            "1": "Regular Delivery",
            "2": "Express Delivery",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _preferred_delivery_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            return self._regular_delivery(session=session)
        elif selected_option == "2":
            return self._express_delivery(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(
                    telco=self.telco, menu={"header": "invalid input"}
                ),
            )

    def _regular_delivery(self, session: dict):
        session_id = session.get("session_id")
        self.stack_prompt(session_id=session_id, prompt="_preferred_delivery")
        self.set_handler(session_id=session_id, method="_regular_delivery_option")
        menu_text = {
            "header": "Please select a time slot",
            "1": "8:00 AM - 11:00 PM",
            "2": "12:00 PM - 3:00 PM",
            "3": "4:00 PM - 7:00 PM",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _regular_delivery_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option in ["1", "2", "3"]:
            return self._deposit_confirmation(session, prompt="_regular_delivery")
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(
                    telco=self.telco, menu={"header": "invalid input"}
                ),
            )

    def _express_delivery(self, session: dict):
        session_id = session.get("session_id")
        self.stack_prompt(session_id=session_id, prompt="_preferred_delivery")
        self.set_handler(session_id=session_id, method="_express_delivery_option")
        menu_text = {
            "header": [
                "To be delivered within 2 hours of placing the order at an extra cost!"
            ],
            "1": "Confirm",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _express_delivery_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            return self._deposit_confirmation(session, prompt="_express_delivery")
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(
                    telco=self.telco, menu={"header": "invalid input"}
                ),
            )

    def _deposit_confirmation(self, session, prompt: str):
        session_id = session.get("session_id")
        self.stack_prompt(session_id=session_id, prompt=prompt)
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
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _deposit_confirmation_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            self.stack_prompt(
                session_id=session_id, prompt=session.get("service_prompts")[-1]
            )
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(
                    telco=self.telco, menu={"header": "invalid input"}
                ),
            )
