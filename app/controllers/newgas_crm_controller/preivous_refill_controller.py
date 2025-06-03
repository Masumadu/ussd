from app.core.service_interfaces import UssdServiceInterface
from app.services import NewgasService, RedisService

from ..base_menu_controller import BaseMenuController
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

    async def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for new order flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        newgas = session.get("newgas")
        previous_order = newgas.get("previous_order")
        self.newgas_data(
            session_id=session_id,
            obj_in={
                "active_order": await self.order_controller.get_active_order(
                    phone=newgas.get("customer").get("customer_phone"),
                    order=newgas.get("active_order"),
                ),
                "newgas_cylinder": await self.newgas_service.get_product_details(
                    product_ids=previous_order.get("product")
                ),
            },
        )
        return await self.execute(session_id=session_id)

    async def _home(self, session: dict, **kwargs):
        """Serves the home menu for back operations"""
        session_id, newgas = session.get("id"), session.get("newgas")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        self.set_handler(session_id=session_id, method="_home_option")
        active_order, address = newgas.get("active_order", {}), newgas.get("address")
        if active_order.get("address_id") == address.get("id"):
            msg = self.registered_user_active_order(active_order.get("reference"))
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=msg.get("header"),
                back=True,
            )
        else:
            header, options = self.refill_controller.summary(
                products=newgas.get("newgas_cylinder")
            )
            msg = self.refill_cylinder_not_found(address.get("address_code"))
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=header or msg.get("header"),
                options=options,
                back=True,
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _home_option(self, session: dict):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id, newgas = session.get("id"), session.get("newgas")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_home")
            return await self._place_order(session, newgas.get("newgas_cylinder"))
        elif selected_option == "0":
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return await self.ussd_retry(session_id=session_id, prompt="_home")

    async def _place_order(self, session: dict, cylinder: list):
        """Handles input on the payment gateway"""
        newgas_order = await self.order_controller.newgas_crm_order(session)
        msg = self.registered_user_order_details(newgas_order, cylinder)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=msg.get("header")
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
