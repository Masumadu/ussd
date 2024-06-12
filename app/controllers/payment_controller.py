from app.services import RedisService

from .base_menu_controller import BaseMenu


class PaymentController(BaseMenu):
    """Serves deposit callbacks"""

    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service
        super().__init__(redis_service)

    def payment_gateway(self, session: dict):
        session_id = session.get("session_id")
        self.set_handler(session_id=session_id, method="payment_gateway_option")
        if self.get_user_data(session_id).has_balance:
            menu_text = {
                "header": "Please choose payment option",
                "1": "MTN",
                "2": "Vodafone",
                "3": "AirtelTigo",
                "4": "Pay from Account Balance",
                "5": "Pay on Delivery",
                "0": "Back",
            }
        else:
            menu_text = {
                "header": "Please choose payment option",
                "1": "MTN",
                "2": "Vodafone",
                "3": "AirtelTigo",
                "4": "Pay on Delivery",
                "0": "Back",
            }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def payment_gateway_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "1":
            return self._mtn(session_id)
        elif selected_option == "2":
            return self._telecel(session_id)
        elif selected_option == "3":
            return self._airtel_tigo(session_id)
        elif selected_option == "4":
            return self._pay_from_account_balance(session_id)
        elif selected_option == "5":
            return self._pay_on_delivery(session_id)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_end(
                session_id=session_id,
                menu_text=self.generate_menu_text(
                    telco=self.telco, menu={"header": "invalid option"}
                ),
            )

    def _mtn(self, session_id):
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *170#, select 6 then option 3 (My Approval) to complete payment",
            ]
        }
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text),
        )

    def _telecel(self, session_id):
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *110#, select 6 then option 5 (Approvals) to complete payment",
            ]
        }
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text),
        )

    def _airtel_tigo(self, session_id):
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *110#, select 6 then option 9 (Approvals) to complete payment",
            ]
        }
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text),
        )

    def _pay_from_account_balance(self, session_id):
        self.stack_prompt(session_id=session_id, prompt="payment_gateway")
        self.set_handler(
            session_id=session_id, method="_pay_from_account_balance_option"
        )
        menu_text = {
            "header": "insufficient balance. Please use an alternative payment option",
            "0": "Back",
        }
        return self.ussd_proceed(
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text)
        )

    def _pay_from_account_balance_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("session_id")
        if selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(
                telco=self.telco, menu={"header": "invalid input"}
            ),
        )

    def _pay_on_delivery(self, session_id):
        menu_text = {
            "header": [
                "Order Placed, Thank You !\n",
                "Order ID:123456",
                "Transaction ID: T1234567",
                "Order Status: Confirmed",
                "Pin: 1234",
                "Estimated delivery: Wed 05, 12 PM",
            ]
        }
        return self.ussd_end(
            session_id=session_id,
            menu_text=self.generate_menu_text(telco=self.telco, menu=menu_text),
        )
