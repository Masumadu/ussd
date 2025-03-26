from app.core.service_interfaces import UssdServiceInterface
from app.models import UserModel
from app.services import NewgasCrmService, RedisService

from .base_menu_controller import BaseMenuController
from .customer_care_controller import CustomerCareController
from .new_refill_controller import NewRefillController
from .order_controller import OrderController
from .preivous_refill_controller import PreviousRefillController


class RegisteredUserController(BaseMenuController):
    """Serves the menu for registered users flow"""

    def __init__(
        self,
        new_refill_controller: NewRefillController,
        previous_refill_controller: PreviousRefillController,
        customer_care_controller: CustomerCareController,
        order_controller: OrderController,
        redis_service: RedisService,
        newgas_crm_service: NewgasCrmService,
    ):
        self.new_refill_controller = new_refill_controller
        self.previous_refill_controller = previous_refill_controller
        self.order_controller = order_controller
        self.redis_service = redis_service
        self.customer_care_controller = customer_care_controller
        self.newgas_service = newgas_crm_service
        super().__init__(redis_service)

    def start(
        self, session_id: str, telco_ussd_service: UssdServiceInterface, user: UserModel
    ):
        """Serves the appropriate menu"""
        session = self.update_session(
            session_id=session_id, obj_in={"user_id": str(user.id), "phone": user.phone}
        )
        self.telco_ussd_service = telco_ussd_service
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id,
            {
                "user": self.newgas_service.get_customer_data(user.phone),
                "previous_order": self.order_controller.get_previous_order(
                    phone=user.phone,
                    order=session.get("newgas", {}).get("previous_order"),
                ),
            },
        )
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        print("this is the home session ", session)
        session_id, newgas = session.get("id"), session.get("newgas")
        self.set_handler(method="_home_option", session_id=session_id)
        data, proceed = self.registered_user_menu(session_id, newgas)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return (
            self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)
            if proceed
            else self.ussd_end(menu=menu_text, session_id=session_id)
        )

    def _home_option(self, session: dict, **kwargs):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id, newgas = session.get("id"), session.get("newgas")
        session["handler"] = None
        if not session.get("base_option"):
            session["base_option"] = selected_option
        self.update_session(session_id=session_id, obj_in=session)
        self.newgas_data(
            session_id,
            {
                "active_order": self.order_controller.get_active_order(
                    phone=newgas.get("user").get("customer_phone"),
                    order=newgas.get("active_order"),
                )
            },
        )
        return self.menu_option(
            session=session, option=session.get("base_option") or selected_option
        )

    def menu_option(self, session: dict, option: str):
        """Serves the base menu for registered users"""
        session_id = session.get("id")
        case = {
            "1": {
                "1": self.new_refill_controller.start,
                "2": self.previous_refill_controller.start,
                "3": self.order_controller.start,
                "4": self.customer_care_controller.start,
            },
            "2": {
                "1": self.previous_refill_controller.start,
                "2": self.order_controller.start,
                "3": self.customer_care_controller.start,
            },
            "3": {
                "1": self.new_refill_controller.start,
                "2": self.order_controller.start,
                "3": self.customer_care_controller.start,
            },
        }
        menus = case.get(session.get("case"))
        selected_menu = menus.get(option)
        if not selected_menu:
            self.update_session(session_id=session_id, obj_in={"base_option": None})
            return self.ussd_retry(session_id=session_id, prompt="_home")
        return selected_menu(
            session_id=session_id, telco_ussd_service=self.telco_ussd_service
        )

    def execute(self, session_id: str, **kwargs):
        """Returns the appropriate menu"""
        session = self.get_session(session_id=session_id)
        if session.get("base_option"):
            return self.menu_option(session=session, option=session.get("base_option"))
        return super().execute(session_id=session_id)
