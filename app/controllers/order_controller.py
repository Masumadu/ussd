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
    """Serves order callbacks"""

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
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        self.update_session(session_id=session.get("id"), obj_in=session)
        return self.ussd_proceed(
            menu=self.registered_user_menu(session_id=session.get("id")),
            session_id=session.get("id"),
        )

    def _home(self, session: dict, **kwargs):
        self.stack_prompt(session_id=session.get("id"), prompt="base_menu")
        self.set_handler(session_id=session.get("id"), method="_home_option")
        menu_text = {
            "header": "Select an option:",
            "1": "Track Status",
            "2": "Cancel",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._track_status(session=session)
        elif selected_option == "2":
            return self._cancel(session=session)
        elif selected_option == "0":
            self.set_handler(session_id=session_id, method="_home")
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def get_active_order(self, user_id: str, phone: str, **kwargs):
        try:
            order = self.user_order_repository.find(
                {"user_id": user_id, "is_current": True, **kwargs}
            )
            newgas_order = self.newgas_service.get_order_details(
                order_id=str(order.newgas_order), user_id=user_id, phone=phone
            )
            if newgas_order.get("status") == "delivered":
                order = self.user_order_repository.update_by_id(
                    obj_id=order.id, obj_in={"is_current": False}
                )
            return order.is_current, newgas_order
        except AppException.NotFoundException:
            return None, None

    def _track_status(self, session: dict, **kwargs):
        session_id = session.get("id")
        is_active, newgas_order = self.get_active_order(
            session.get("user_id"), session.get("phone")
        )
        if is_active:
            self.stack_prompt(session_id=session_id, prompt="_home")
            self.set_handler(session_id=session_id, method="_track_status_option")
            menu_text = {
                "header": [
                    "Thank you for your order !\n",
                    f"Order ID: {newgas_order.get('reference')}",
                    f"Transaction ID: {newgas_order.get('transaction_id')}",
                    f"Order Status: {newgas_order.get('status')}",
                    f"Pin: {newgas_order.get('pin')}",
                    f"Estimated delivery: {newgas_order.get('eta')}",
                ]
            }
            return self.ussd_end(session_id=session_id, menu=menu_text)
        menu_text = {"header": "You don't have any pending order", "0": "Back"}
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _track_status_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_track_status")

    def _cancel(self, session: dict, **kwargs):
        session_id = session.get("id")
        is_active, newgas_order = self.get_active_order(
            session.get("user_id"), session.get("phone")
        )
        if is_active:
            self.stack_prompt(session_id=session_id, prompt="_home")
            self.set_handler(session_id=session_id, method="_cancel_option")
            menu_text = {
                "header": "Are you sure you want to cancel this order?",
                "1": "Yes, cancel",
                "0": "Back",
            }
            self.newgas_data(session_id, {"order_id": newgas_order.get("order_id")})
        else:
            menu_text = {"header": "You don't have any pending order", "0": "Back"}
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cancel_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._cancel_confirmation(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_cancel")

    def _cancel_confirmation(self, session):
        session_id = session.get("id")
        newgas_order = (session.get("newgas").get("order_id"),)
        self.newgas_service.cancel_order(
            order_id=session.get("newgas").get("order_id"),
            user_id=session.get("user_id"),
            phone=session.get("phone"),
        )
        self.user_order_repository.update(
            filter_params={"newgas_order": newgas_order}, obj_in={"is_current": False}
        )
        menu_text = {
            "header": [
                "Order cancelled successfully\n"
                "Your refund amount minus the delivery",
                "fee has been credited to your Newgas",
                "account for future use.",
            ]
        }
        return self.ussd_end(session_id=session_id, menu=menu_text)

    def get_order(self, filter: dict):
        return self.user_order_repository.find(filter)

    def log_order(self, data):
        return self.user_order_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "type": ORDER_TYPE.get(data.get("order_type")),
                "payable_amount": data.get("payable_amount"),
                "newgas_order": data.get("newgas_order"),
            }
        )

    def log_order_item(self, data):
        self.user_order_item_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "order_id": data.get("order_id"),
                "cylinder_id": data.get("cylinder_id"),
                "material_type": data.get("material"),
                "measuring_unit": data.get("cylinder"),
                "weight": data.get("size"),
                "quantity": data.get("quantity"),
            }
        )

    def log_order_delivery(self, data):
        return self.user_order_delivery_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "order_id": data.get("order_id"),
                "type": data.get("type"),
                "time_slot": data.get("time_slot"),
                "newgas_order_delivery": data.get("delivery_id"),
            }
        )
