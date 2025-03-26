from app.core.service_interfaces import UssdServiceInterface
from app.services import NewgasCrmService, RedisService

from .base_menu_controller import BaseMenuController
from .order_controller import OrderController
from .refill_controller import RefillController


class PreviousRefillController(BaseMenuController):
    """Serves the menu for new order flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_crm_service: NewgasCrmService,
        order_controller: OrderController,
        refill_controller: RefillController,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_crm_service
        self.order_controller = order_controller
        self.refill_controller = refill_controller
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for new order flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        previous_order = session.get("newgas").get("previous_order")
        self.newgas_data(
            session_id=session_id,
            obj_in={
                "newgas_cylinder": self.newgas_service.get_product_details(
                    product_ids=previous_order.get("product")
                ),
                "order_type": "previous",
            },
        )
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        """Serves the base menu for back operations"""
        session["base_option"] = None
        session = self.update_session(session_id=session.get("id"), obj_in=session)
        session_id, newgas = session.get("id"), session.get("newgas")
        data, _ = self.registered_user_menu(session_id, newgas)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"))

    def _home(self, session: dict, **kwargs):
        """Serves the home menu for back operations"""
        session_id, newgas = session.get("id"), session.get("newgas")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        self.set_handler(session_id=session_id, method="_home_option")
        active_order = newgas.get("active_order")
        if not active_order:
            header, options = self.refill_controller.summary(
                products=newgas.get("newgas_cylinder")
            )
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=header,
                options=options,
                back=True,
            )
        else:
            data = self.registered_user_active_order(active_order.get("reference"))
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=data.get("header"),
                back=True,
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _home_option(self, session: dict):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id, newgas = session.get("id"), session.get("newgas")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_home")
            return self._place_order(session, newgas.get("newgas_cylinder"))
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _place_order(self, session: dict, cylinder: list):
        """Handles input on the payment gateway"""
        print("this is the session ", session)
        newgas_order = self.order_controller.newgas_crm_order(session)
        data = self.registered_user_order_details(newgas_order, cylinder)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=data.get("header")
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
