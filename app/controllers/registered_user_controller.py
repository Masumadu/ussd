from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from app.models import UserModel
from app.services import NewgasService, RedisService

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
        newgas_service: NewgasService,
    ):
        self.new_refill_controller = new_refill_controller
        self.previous_refill_controller = previous_refill_controller
        self.order_controller = order_controller
        self.redis_service = redis_service
        self.customer_care_controller = customer_care_controller
        self.newgas_service = newgas_service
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
                "user_id": str(user.newgas_user_id),
                "phone": user.phone,
                "active_order": self.order_controller.get_active_order(
                    user_id=str(user.newgas_user_id),
                    phone=user.phone,
                    active_order=session.get("newgas", {}).get("active_order"),
                ),
            },
        )
        return self.execute(session_id=session_id)

    def get_regular_delivery(self, user_id: str, phone: str, delivery: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not delivery:
                return self.newgas_service.get_regular_delivery(
                    user_id=user_id, phone=phone
                )
            return delivery
        except AppException.BadRequestException:
            return False

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        self.set_handler(method="_home_option", session_id=session.get("id"))
        data = self.registered_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict, **kwargs):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        session["handler"] = None
        newgas = session.get("newgas")
        if not session.get("base_option"):
            session["base_option"] = selected_option
        self.update_session(session_id=session_id, obj_in=session)
        self.newgas_data(
            session_id,
            {
                "delivery": self.get_regular_delivery(
                    user_id=newgas.get("user_id"),
                    phone=newgas.get("phone"),
                    delivery=newgas.get("delivery"),
                )
            },
        )
        return self.menu_option(
            session_id=session_id, option=session.get("base_option") or selected_option
        )

    def menu_option(self, session_id: str, option: str):
        """Serves the base menu for registered users"""
        menus = {
            # "1": self.previous_refill_controller.start,
            "1": self.new_refill_controller.start,
            "2": self.order_controller.start,
            "3": self.customer_care_controller.start,
        }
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
            return self.menu_option(
                session_id=session_id, option=session.get("base_option")
            )
        return super().execute(session_id=session_id)
