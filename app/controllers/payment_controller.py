from app.services import NewgasService, RedisService

from .base_menu_controller import BaseMenuController
from .order_controller import OrderController


class PaymentController(BaseMenuController):
    """Serves deposit callbacks"""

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
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="payment_gateway_option")
        menu_text = self.dynamic_menu_option(
            header="please choose payment option",
            options=["pay on delivery"],
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def payment_gateway_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._pay_on_delivery(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="payment_gateway")

    def _mtn(self, session: dict):
        self.newgas_service.verify_payment_phone(
            user_id=session.get("user_id"), phone=session.get("phone_local")
        )
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *170#, select 6 then option 3 (My Approval) to complete payment",
            ]
        }
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)

    def _telecel(self, session_id):
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *110#, select 6 then option 5 (Approvals) to complete payment",
            ]
        }
        return self.ussd_end(session_id=session_id, menu=menu_text)

    def _airtel_tigo(self, session_id):
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *110#, select 6 then option 9 (Approvals) to complete payment",
            ]
        }
        return self.ussd_end(session_id=session_id, menu=menu_text)

    def _pay_from_account_balance(self, session_id, **kwargs):
        self.stack_prompt(session_id=session_id, prompt="payment_gateway")
        self.set_handler(
            session_id=session_id, method="_pay_from_account_balance_option"
        )
        menu_text = {
            "header": "Insufficient balance. Please use an alternative payment option",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _pay_from_account_balance_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(
            session_id=session_id, prompt="_pay_from_account_balance"
        )

    def _pay_on_delivery(self, session: dict):
        confirmed_order = self.create_order(session)
        menu_text = {
            "header": [
                "Order Placed, Thank You !\n",
                f"Order ID: {confirmed_order.get('reference')}",
                f"Transaction ID: {confirmed_order.get('transaction_id')}",
                f"Order Status: {confirmed_order.get('status')}",
                f"Pin: {confirmed_order.get('pin')}",
                f"Estimated delivery: {confirmed_order.get('eta')}",
            ]
        }
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)

    def create_order(self, session: dict):
        newgas_data = session.get("newgas")
        print("now playing order")
        newgas_order = self.newgas_service.place_order(
            data=newgas_data,
            user_id=newgas_data.get("user_id"),
            phone=newgas_data.get("phone"),
        )
        print("order is placed ", newgas_order)
        session = self.newgas_data(session.get("id"), {"order": newgas_order})
        order_log = self.order_controller.log_order(
            data={
                "user_id": session.get("user_id"),
                "type": newgas_data.get("order_type"),
                "payable_amount": newgas_order.get("payable_amount"),
                "newgas_order": newgas_order.get("order_id"),
            }
        )
        print("order is logged")
        self.order_controller.log_order_item(
            data={
                "user_id": session.get("user_id"),
                "order_id": order_log.id,
                "cylinder_id": newgas_order.get("cylinder_id"),
                "material_type": newgas_data.get("newgas_cylinder").get("material"),
                "measuring_unit": newgas_data.get("newgas_cylinder").get("unit"),
                "weight": newgas_data.get("newgas_cylinder").get("size"),
                "quantity": newgas_data.get("quantity"),
            }
        )
        print("order item is logged")
        self.order_controller.log_order_delivery(
            data={
                "user_id": session.get("user_id"),
                "order_id": order_log.id,
                "type": newgas_data.get("delivery").get("type"),
                "time_slot": newgas_data.get("delivery_option", {}).get("label"),
                "newgas_order_delivery": newgas_order.get("delivery_id"),
            }
        )
        return self.newgas_service.confirm_order(
            user_id=newgas_data.get("user_id"),
            phone=newgas_data.get("phone"),
            order_id=newgas_order.get("order_id"),
        )
