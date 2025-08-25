from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from app.repositories import UserOrderRepository, UserRepository
from app.services import NewgasService, RedisService

from ..base_menu_controller import BaseMenuController


class OrderController(BaseMenuController):
    """Serves the menu for order flow"""

    def __init__(
        self,
        user_repository: UserRepository,
        user_order_repository: UserOrderRepository,
        newgas_service: NewgasService,
        redis_service: RedisService,
    ):
        self.user_repository = user_repository
        self.user_order_repository = user_order_repository
        self.newgas_service = newgas_service
        super().__init__(redis_service=redis_service)

    async def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for the ussd flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        newgas = session.get("newgas")
        self.newgas_data(
            session_id,
            {
                "active_order": await self.get_active_order(
                    phone=newgas.get("customer").get("customer_phone"),
                    order=newgas.get("active_order"),
                )
            },
        )
        return await self.execute(session_id=session_id)

    async def get_active_order(self, phone: str, order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not order:
                return await self.newgas_service.active_order(phone=phone)
            return order
        except AppException.BadRequestException:
            return {}

    async def outstanding_orders(self, phone: str, order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not order:
                return await self.newgas_service.outstanding_orders(phone=phone)
            return order
        except AppException.BadRequestException:
            return []

    async def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        self.stack_prompt(session_id=session.get("id"), prompt="base_menu")
        session_id, newgas = session.get("id"), session.get("newgas")
        self.set_handler(session_id=session.get("id"), method="_home_option")
        active_order, address = newgas.get("active_order", {}), newgas.get("address")
        if active_order.get("address_id") == address.get("id"):
            products = await self.newgas_service.get_product_details(
                product_ids=active_order.get("product")
            )
            msg = self.order_status(active_order, products)
            menu_text = self.dynamic_menu_option(
                session_id=session_id, header=msg.get("header"), back=True
            )
        else:
            msg = self.no_active_order()
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=msg.get("header"),
                back=True,
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _home_option(self, session: dict):
        """Handles user's input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "0":
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#" and session.get("next"):
            return self.ussd_next(session_id=session_id, prompt="_home")
        return await self.ussd_retry(session_id=session_id, prompt="_home")

    async def get_previous_order(self, phone: str, order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not order:
                return await self.newgas_service.previous_refill_order(phone=phone)
            return order
        except AppException.BadRequestException:
            return False

    async def log_order(self, data):
        """Keeps a history of users orders"""
        return await self.user_order_repository.create(
            obj_in={
                "user_id": data.get("user_id"),
                "newgas_order": data.get("newgas_order"),
                "is_confirmed": True,
            }
        )

    async def newgas_crm_order(self, session: dict):
        """Handle ussd calls to NewGas to create a new order"""
        newgas = session.get("newgas")
        newgas_order = await self.newgas_service.place_order(data=newgas)
        await self.log_order(
            data={
                "user_id": newgas.get("customer").get("user_id"),
                "newgas_order": str(newgas_order.get("order_id")),
            }
        )
        return newgas_order
