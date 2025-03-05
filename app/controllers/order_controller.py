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
        user_order_repository: UserOrderRepository,
        user_order_delivery_repository: UserOrderDeliveryRepository,
        user_order_item_repository: UserOrderItemRepository,
        newgas_service: NewgasService,
        redis_service: RedisService,
    ):
        self.user_repository = user_repository
        self.user_order_repository = user_order_repository
        self.user_order_item_repository = user_order_item_repository
        self.user_order_delivery_repository = user_order_delivery_repository
        self.newgas_service = newgas_service
        super().__init__(redis_service=redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for the ussd flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id,
            {
                "active_order": self.get_active_order(
                    user_id=session.get("newgas").get("user_id"),
                    phone=session.get("phone"),
                    active_order=session.get("newgas", {}).get("active_order"),
                )
            },
        )
        return self.execute(session_id=session_id)

    def get_active_order(self, user_id: str, phone: str, active_order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not active_order:
                return self.newgas_service.active_order(user_id=user_id, phone=phone)
            return active_order
        except AppException.BadRequestException:
            return False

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
        session_id = session.get("id")
        if session.get("newgas").get("active_order"):
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=f"Thank you for your order!\nOrder ID: {newgas_order.get('reference')}\nTransaction ID: {newgas_order.get('transaction_id')}\nOrder Status: {newgas_order.get('status')}\nPin: {newgas_order.get('pin')}\nEstimated delivery: {newgas_order.get('eta')}",  # noqa
                back=True,
            )
            return self.ussd_end(session_id=session_id, menu=menu_text)
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header="You have no pending order.", back=True
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _home_option(self, session: dict):
        """Handles user's input on the home menu"""
        session_id = session.get("id")
        if session.get("current_input") == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def get_previous_order(self, user_id: str, phone: str, previous_order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not previous_order:
                return self.newgas_service.previous_refill_order(
                    user_id=user_id, phone=phone
                )
            return previous_order
        except AppException.BadRequestException:
            return False

    def log_order(self, data):
        """Keeps a history of users orders"""
        return self.user_order_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "type": data.get("order_type"),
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

    def newgas_order(self, session: dict):
        """Handle ussd calls to NewGas to create a new order"""
        newgas_data = session.get("newgas")
        newgas_order = self.newgas_service.place_order(data=newgas_data)
        print("this is the newgas order ", newgas_order)
        confirmed_order = self.newgas_service.confirm_order(
            user_id=newgas_data.get("user_id"),
            phone=newgas_data.get("phone"),
            order_id=newgas_order.get("order_id"),
        )
        print("this is the confirmed newgas order ", confirmed_order)
        order_log = self.log_order(
            data={
                "user_id": session.get("user_id"),
                "order_type": newgas_data.get("order_type"),
                "payable_amount": newgas_order.get("payable_amount"),
                "newgas_order": newgas_order.get("order_id"),
            }
        )
        self.log_order_item(
            data={
                "user_id": session.get("user_id"),
                "order_id": order_log.id,
                "cylinder": newgas_order.get("cylinder_id"),
                "material": newgas_data.get("newgas_cylinder").get("material"),
                "unit": newgas_data.get("newgas_cylinder").get("unit"),
                "size": newgas_data.get("newgas_cylinder").get("size"),
                "quantity": newgas_order.get("quantity"),
            }
        )
        self.log_order_delivery(
            data={
                "user_id": session.get("user_id"),
                "order_id": order_log.id,
                "type": newgas_data.get("delivery").get("type"),
                "time_slot": newgas_data.get("delivery_option", {}).get("label"),
                "delivery_id": newgas_order.get("delivery_id"),
            }
        )
        return confirmed_order
