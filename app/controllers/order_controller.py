from app.constants import ORDER_TYPE
from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from app.repositories import (
    UserOrderDeliveryRepository,
    UserOrderItemRepository,
    UserOrderRepository,
    UserRepository,
)
from app.services import NewgasService, RedisService

from .base_menu_controller import BaseMenuController


class OrderController(BaseMenuController):
    """Serves the menu for order flow"""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_service: RedisService,
        newgas_service: NewgasService,
        user_order_repository: UserOrderRepository,
        user_order_delivery_repository: UserOrderDeliveryRepository,
        user_order_item_repository: UserOrderItemRepository,
    ):
        self.user_repository = user_repository
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.user_order_repository = user_order_repository
        self.user_order_item_repository = user_order_item_repository
        self.user_order_delivery_repository = user_order_delivery_repository
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for the ussd flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        pending_order = self.get_active_order(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        self.update_session(
            session_id=session_id, obj_in={"active_order": pending_order}
        )
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        """Serves the base menu for back operations"""
        session["base_option"] = None
        self.update_session(session_id=session.get("id"), obj_in=session)
        data = self.registered_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"))

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        self.stack_prompt(session_id=session.get("id"), prompt="base_menu")
        self.set_handler(session_id=session.get("id"), method="_home_option")
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header="Select an option",
            options=["Track Status", "Cancel"],
            back=True,
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict):
        """Handles user's input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._track_status(session=session)
        elif selected_option == "2":
            return self._cancel(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def get_active_order(self, user_id: str, phone: str):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            return self.newgas_service.active_order(user_id, phone)
        except AppException.BadRequestException:
            return False

    def _track_status(self, session: dict, **kwargs):
        """Serves the menu for tracking order"""
        session_id = session.get("id")
        newgas_order = session.get("active_order")
        if newgas_order:
            self.stack_prompt(session_id=session_id, prompt="_home")
            self.set_handler(session_id=session_id, method="_track_status_option")
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=f"Thank you for your order!\n Order ID: {newgas_order.get('reference')}\n Transaction ID: {newgas_order.get('transaction_id')}\n Order Status: {newgas_order.get('status')}\n Pin: {newgas_order.get('pin')}\n Estimated delivery: {newgas_order.get('eta')}",  # noqa
                back=True,
            )
            return self.ussd_end(session_id=session_id, menu=menu_text)
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header="You have no pending order.", back=True
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _track_status_option(self, session: dict):
        """Handles user's input for on the track status menu"""
        session_id = session.get("id")
        if session.get("current_input") == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_track_status")

    def _cancel(self, session: dict, **kwargs):
        """Serves the menu for canceling order"""
        session_id = session.get("id")
        newgas_order = session.get("active_order")
        if newgas_order:
            self.stack_prompt(session_id=session_id, prompt="_home")
            self.set_handler(session_id=session_id, method="_cancel_option")
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header="Are you sure you want to cancel this order?",
                options=["Yes, Cancel"],
                back=True,
            )
            self.newgas_data(session_id, {"order_id": newgas_order.get("order_id")})
        else:
            menu_text = self.dynamic_menu_option(
                session_id=session_id, header="You have no pending order.", back=True
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cancel_option(self, session: dict, **kwargs):
        """Handles user's input on the cancel order menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._cancel_confirmation(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_cancel")

    def _cancel_confirmation(self, session):
        """Handles ussd calls to NewGas for order cancellation"""
        session_id = session.get("id")
        newgas_order = session.get("newgas").get("order_id")
        try:
            self.newgas_service.cancel_order(
                order_id=newgas_order,
                user_id=session.get("newgas").get("user_id"),
                phone=session.get("phone"),
            )
            header = "Your order has been successfully canceled."
        except AppException.BadRequestException:
            header = "Your order is in transit and cannot be canceled."
        menu_text = self.dynamic_menu_option(session_id=session_id, header=header)
        return self.ussd_end(session_id=session_id, menu=menu_text)

    def log_order(self, data):
        """Keeps a history of users orders"""
        return self.user_order_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "type": ORDER_TYPE.get(data.get("order_type")),
                "payable_amount": data.get("payable_amount"),
                "newgas_order": data.get("newgas_order"),
            }
        )

    def log_order_item(self, data):
        """Keeps a history of users order items"""
        self.user_order_item_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "order_id": data.get("order_id"),
                "cylinder_id": data.get("cylinder"),
                "material_type": data.get("material"),
                "measuring_unit": data.get("unit"),
                "weight": data.get("size"),
                "quantity": data.get("quantity"),
            }
        )

    def log_order_delivery(self, data):
        """Keeps a history of users order delivery addresses"""
        return self.user_order_delivery_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "order_id": data.get("order_id"),
                "type": data.get("type"),
                "time_slot": data.get("time_slot"),
                "newgas_order_delivery": data.get("delivery_id"),
            }
        )
