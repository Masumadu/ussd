from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from app.repositories import (
    UserOrderDeliveryRepository,
    UserOrderItemRepository,
    UserOrderRepository,
    UserRepository,
)
from app.services import NewgasCrmService, RedisService

from .base_menu_controller import BaseMenuController


class OrderController(BaseMenuController):
    """Serves the menu for order flow"""

    def __init__(
        self,
        user_repository: UserRepository,
        user_order_repository: UserOrderRepository,
        user_order_delivery_repository: UserOrderDeliveryRepository,
        user_order_item_repository: UserOrderItemRepository,
        newgas_crm_service: NewgasCrmService,
        redis_service: RedisService,
    ):
        self.user_repository = user_repository
        self.user_order_repository = user_order_repository
        self.user_order_item_repository = user_order_item_repository
        self.user_order_delivery_repository = user_order_delivery_repository
        self.newgas_service = newgas_crm_service
        super().__init__(redis_service=redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for the ussd flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        newgas = session.get("newgas")
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id,
            {
                "active_order": self.get_active_order(
                    phone=newgas.get("user").get("customer_phone"),
                    order=newgas.get("active_order"),
                )
            },
        )
        return self.execute(session_id=session_id)

    def get_active_order(self, phone: str, order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not order:
                return self.newgas_service.active_order(phone=phone)
            return order
        except AppException.BadRequestException:
            return False

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        self.stack_prompt(session_id=session.get("id"), prompt="base_menu")
        session_id, newgas = session.get("id"), session.get("newgas")
        self.set_handler(session_id=session.get("id"), method="_home_option")
        active_order = newgas.get("active_order")
        if active_order:
            data = self.registered_user_order_details(
                active_order,
                self.newgas_service.get_product_details(
                    product_ids=active_order.get("product")
                ),
            )
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=data.get("header"),
                back=True,
            )
            return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header="You have no pending order.\n Thank You",
            back=True,
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _home_option(self, session: dict):
        """Handles user's input on the home menu"""
        session_id = session.get("id")
        if session.get("current_input") == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def get_previous_order(self, phone: str, order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not order:
                return self.newgas_service.previous_refill_order(phone=phone)
            return order
        except AppException.BadRequestException:
            return False

    def log_order(self, data):
        """Keeps a history of users orders"""
        return self.user_order_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "type": data.get("order_type"),
                "newgas_order": data.get("newgas_order"),
            }
        )

    def newgas_crm_order(self, session: dict):
        """Handle ussd calls to NewGas to create a new order"""
        newgas = session.get("newgas")
        newgas_order = self.newgas_service.place_order(data=newgas)
        self.log_order(
            data={
                "user_id": session.get("user_id"),
                "order_type": newgas.get("order_type"),
                "newgas_order": newgas_order.get("order_id"),
            }
        )
        return newgas_order
