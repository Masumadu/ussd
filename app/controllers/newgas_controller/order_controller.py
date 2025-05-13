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

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for the ussd flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def get_active_order(self, customer: dict, address: dict, order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not order:
                return self.newgas_service.active_order(
                    customer=customer, address=address
                )
            return order
        except AppException.BadRequestException:
            return False

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        self.stack_prompt(session_id=session.get("id"), prompt="base_menu")
        session_id, newgas = session.get("id"), session.get("newgas")
        self.set_handler(session_id=session.get("id"), method="_home_option")
        active_order = newgas.get("active_order")
        if active_order:
            order_items = self.newgas_service.order_item_products(
                order_items=active_order.get("order_items")
            )
            data = self.registered_user_order_details(
                order=active_order, cylinders=order_items
            )
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=data.get("header"),
                back=True,
            )
            return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header="You have no pending order.\n Thank You",
            back=True,
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _home_option(self, session: dict):
        """Handles user's input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def get_previous_order(self, customer: dict, address_id: str, order: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not order:
                return self.newgas_service.previous_refill_order(
                    customer_id=customer.get("id"),
                    phone=customer.get("phone"),
                    address_id=address_id,
                )
            return order
        except AppException.BadRequestException:
            return None

    def place_order(self, session: dict):
        """Handle ussd calls to NewGas to create a new order"""
        newgas = session.get("newgas")
        order = self.newgas_service.place_order(data=newgas)
        self.newgas_data(session_id=session.get("id"), obj_in={"order": order})
        self.user_order_repository.create(
            obj_in={
                "user_id": session.get("user_id"),
                "newgas_order": order.get("id"),
            }
        )
        return order

    def repeat_order(self, session: dict):
        """Handle ussd calls to NewGas to create a new order"""
        newgas = session.get("newgas")
        order = self.newgas_service.repeat_order(
            customer=newgas.get("customer"), address=newgas.get("address")
        )
        self.newgas_data(session_id=session.get("id"), obj_in={"order": order})
        self.user_order_repository.create(
            obj_in={
                "user_id": session.get("user_id"),
                "newgas_order": order.get("id"),
            }
        )
        return order

    def confirm_order(self, newgas_data: dict):
        """Keeps a history of users orders"""
        order = self.newgas_service.confirm_order(
            customer=newgas_data.get("customer"), order=newgas_data.get("order")
        )
        self.user_order_repository.update(
            filter_params={"newgas_order": order.get("id")},
            obj_in={"is_confirmed": True},
        )
        return order
