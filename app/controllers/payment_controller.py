from app.services import NewgasService, RedisService

from .base_menu_controller import BaseMenuController
from .order_controller import OrderController


class PaymentController(BaseMenuController):
    """Serves the menu for payment flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        order_controller: OrderController,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.order_controller = order_controller
        super().__init__(redis_service)

    def payment_gateway(self, session: dict, **kwargs):
        """Serves the menu for available options"""
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="payment_gateway_option")
        menu_text = self.dynamic_menu_option(
            header="Please select an option",
            options=["Pay on Delivery"],
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def payment_gateway_option(self, session: dict):
        """Handles the input on the payment gateway menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._pay_on_delivery(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="payment_gateway")

    def _pay_on_delivery(self, session: dict):
        """Handles input on the payment gateway"""
        confirmed_order = self.create_order(session)
        menu_text = self.dynamic_menu_option(
            header=[
                "Order Placed, Thank You !\n",
                f"Order ID: {confirmed_order.get('reference')}",
                f"Transaction ID: {confirmed_order.get('transaction_id')}",
                f"Order Status: {confirmed_order.get('status')}",
                f"Pin: {confirmed_order.get('pin')}",
                f"Estimated delivery: {confirmed_order.get('eta')}",
            ],
            back=False,
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)

    def create_order(self, session: dict):
        """Handle ussd calls to NewGas to create a new order"""
        newgas_data = session.get("newgas")
        newgas_order = self.newgas_service.place_order(
            data=newgas_data,
            user_id=newgas_data.get("user_id"),
            phone=newgas_data.get("phone"),
        )
        confirmed_order = self.newgas_service.confirm_order(
            user_id=newgas_data.get("user_id"),
            phone=newgas_data.get("phone"),
            order_id=newgas_order.get("order_id"),
        )
        self.newgas_data(session.get("id"), {"order": newgas_order})
        order_log = self.order_controller.log_order(
            data={
                "user_id": session.get("user_id"),
                "order_type": newgas_data.get("order_type"),
                "payable_amount": newgas_order.get("payable_amount"),
                "newgas_order": newgas_order.get("order_id"),
            }
        )
        self.order_controller.log_order_item(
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
        self.order_controller.log_order_delivery(
            data={
                "user_id": session.get("user_id"),
                "order_id": order_log.id,
                "type": newgas_data.get("delivery").get("type"),
                "time_slot": newgas_data.get("delivery_option", {}).get("label"),
                "delivery_id": newgas_order.get("delivery_id"),
            }
        )
        return confirmed_order
