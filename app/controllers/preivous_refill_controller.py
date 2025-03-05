from app.core.service_interfaces import UssdServiceInterface
from app.services import NewgasService, RedisService

from .base_menu_controller import BaseMenuController
from .order_controller import OrderController
from .refill_controller import RefillController


class PreviousRefillController(BaseMenuController):
    """Serves the menu for new order flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        order_controller: OrderController,
        refill_controller: RefillController,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.order_controller = order_controller
        self.refill_controller = refill_controller
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for new order flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id=session_id,
            obj_in={
                "previous_order": self.order_controller.get_previous_order(
                    user_id=session.get("newgas").get("user_id"),
                    phone=session.get("newgas").get("phone"),
                    previous_order=session.get("newgas").get("previous_order"),
                )
            },
        )
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        """Serves the base menu for back operations"""
        session["base_option"] = None
        session = self.update_session(session_id=session.get("id"), obj_in=session)
        data = self.registered_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"))

    def _home(self, session: dict, **kwargs):
        """Serves the home menu for back operations"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        self.set_handler(session_id=session_id, method="_home_option")
        newgas_data = session.get("newgas")
        if not newgas_data.get("active_order"):
            if newgas_data.get("previous_order"):
                header, options = self.order_summary(session.get("previous_order"))
                menu_text = self.dynamic_menu_option(
                    session_id=session_id,
                    header=header,
                    options=options,
                    back=True,
                )
            else:
                menu_text = self.dynamic_menu_option(
                    session_id=session_id,
                    header="You have no refill orders. Please place one.",
                    back=True,
                )
        else:
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header="Your current order is still pending",
                back=True,
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _home_option(self, session: dict):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_home")
            return self._place_order(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return self.ussd_retry(session_id=session_id, prompt="_home")

    # noinspection PyMethodMayBeStatic
    def order_summary(self, order: dict):
        """Serves the menu for refill summary"""
        gas_cost = order.get("gas_cost")
        delivery_cost = order.get("cost")
        header = f"Cylinder Size: {newgas_cylinder.get('label')}\n Gas Cost: GHS {gas_cost}\n Delivery Charge: GHS {delivery_cost}\n Total Cost: GHS {round(sum((float(gas_cost), float(delivery_cost))), 2)}"  # noqa
        return header, ["Confirm Order"]

    def _place_order(self, session: dict):
        """Handles input on the payment gateway"""
        newgas_order = self.order_controller.newgas_order(session)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=f"Order Successfully Placed, Thank You!\nOrder ID: {newgas_order.get('reference')}\nInvoice Number: {newgas_order.get('invoice_number')}\nOrder Status: {newgas_order.get('status')}\nPin: {newgas_order.get('pin')}",  # noqa
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
