from app.services import RedisService

from .base_menu_controller import BaseMenuController


class PaymentController(BaseMenuController):
    """Serves deposit callbacks"""

    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service
        super().__init__(redis_service)

    def payment_gateway(self, session: dict):
        phone = session.get("phone")
        self.set_handler(phone=phone, method="payment_gateway_option")
        if self.get_user_data(phone).has_balance:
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
        return self.ussd_proceed(menu=menu_text)

    def payment_gateway_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        phone = session.get("phone")
        user = self.get_user_data(phone)
        if selected_option == "1":
            return self._mtn(phone)
        elif selected_option == "2":
            return self._telecel(phone)
        elif selected_option == "3":
            return self._airtel_tigo(phone)
        elif user.has_balance:
            if selected_option == "4":
                return self._pay_from_account_balance(phone)
            elif selected_option == "5":
                return self._pay_on_delivery(phone)
        elif selected_option == "4":
            return self._pay_on_delivery(phone)
        elif selected_option == "0":
            return self.ussd_back(phone=phone, session=session)
        else:
            return self.ussd_end(phone=phone, menu={"header": "invalid option"})

    def _mtn(self, phone):
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *170#, select 6 then option 3 (My Approval) to complete payment",
            ]
        }
        return self.ussd_end(phone=phone, menu=menu_text)

    def _telecel(self, phone):
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *110#, select 6 then option 5 (Approvals) to complete payment",
            ]
        }
        return self.ussd_end(phone=phone, menu=menu_text)

    def _airtel_tigo(self, phone):
        menu_text = {
            "header": [
                "Thank you for your order!\n",
                "Dial *110#, select 6 then option 9 (Approvals) to complete payment",
            ]
        }
        return self.ussd_end(phone=phone, menu=menu_text)

    def _pay_from_account_balance(self, phone):
        self.stack_prompt(phone=phone, prompt="payment_gateway")
        self.set_handler(phone=phone, method="_pay_from_account_balance_option")
        menu_text = {
            "header": "insufficient balance. Please use an alternative payment option",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text)

    def _pay_from_account_balance_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        phone = session.get("phone")
        if selected_option == "0":
            return self.ussd_back(phone=phone, session=session)
        return self.ussd_end(phone=phone, menu={"header": "invalid input"})

    def _pay_on_delivery(self, phone):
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
        return self.ussd_end(phone=phone, menu=menu_text)
