from app.enums import TelcoEnum
from app.repositories import UserRepository
from app.services import RedisService

from .base_menu_controller import BaseMenu


class OrderController(BaseMenu):
    """Serves order callbacks"""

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
            "header": "Select an option:",
            "1": "Track Status",
            "2": "Cancel",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _home_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            return self._track_status(session=session)
        elif selected_option == "2":
            return self._cancel(session=session)
        elif selected_option == "0":
            self.set_handler(session_id=session_id, method="_home")
            return self.ussd_back(session_id, session=session)
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "invalid input"}
            ),
        )

    def _track_status(self, session: dict):
        session_id = session.get("session_id")
        order = True
        self.stack_prompt(session_id=session_id, prompt="_home")
        self.set_handler(session_id=session_id, method="_track_status_option")
        if order:
            menu_text = {
                "header": [
                    "Thank you for your order !\n",
                    "Order ID:123456",
                    "Transaction ID: T123455",
                    "Order Status: In Progress",
                    "Pin :1234",
                    "Estimated delivery: Wed, 05 12 PM",
                ]
            }
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text),
            )
        menu_text = {"header": "You don't have any pending order", "0": "Back"}
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _track_status_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(
                    telco=self.telco, menu={"header": "invalid input"}
                ),
            )

    def _cancel(self, session: dict, **kwargs):
        session_id = session.get("session_id")
        self.stack_prompt(session_id=session_id, prompt="_home")
        self.set_handler(session_id=session_id, method="_cancel_option")
        menu_text = {
            "header": "Are you sure you want to cancel this order?",
            "1": "Yes, cancel",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _cancel_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            return self._cancel_confirmation(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(
                    telco=self.telco, menu={"header": "invalid input"}
                ),
            )

    def _cancel_confirmation(self, session, **kwargs):
        session_id = session.get("session_id")
        menu_text = {
            "header": [
                "Order cancelled successfully\n"
                "Your refund amount minus the delivery",
                "fee has been credited to your Newgas",
                "account for future use.",
            ]
        }
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text),
        )
