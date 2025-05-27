from app.core.service_interfaces import UssdServiceInterface
from app.models import UserModel
from app.services import NewgasService, RedisService

from ..base_menu_controller import BaseMenuController
from .customer_care_controller import CustomerCareController
from .new_refill_controller import NewRefillController
from .order_controller import OrderController
from .preivous_refill_controller import PreviousRefillController


class RegisteredUserController(BaseMenuController):
    """Serves the menu for registered users flow"""

    def __init__(
        self,
        new_refill_controller: NewRefillController,
        previous_refill_controller: PreviousRefillController,
        customer_care_controller: CustomerCareController,
        order_controller: OrderController,
        redis_service: RedisService,
        newgas_service: NewgasService,
    ):
        self.new_refill_controller = new_refill_controller
        self.previous_refill_controller = previous_refill_controller
        self.order_controller = order_controller
        self.redis_service = redis_service
        self.customer_care_controller = customer_care_controller
        self.newgas_service = newgas_service
        super().__init__(redis_service)

    async def start(
        self, session_id: str, telco_ussd_service: UssdServiceInterface, user: UserModel
    ):
        """Serves the appropriate menu"""
        session = self.update_session(
            session_id=session_id, obj_in={"user_id": str(user.id), "phone": user.phone}
        )
        self.telco_ussd_service = telco_ussd_service
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id,
            {
                "customer": await self.newgas_service.get_customer_data(user.phone),
                "previous_order": await self.order_controller.get_previous_order(
                    phone=user.phone,
                    order=session.get("newgas", {}).get("previous_order"),
                ),
            },
        )
        return await self.execute(session_id=session_id)

    async def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        newgas = session.get("newgas")
        (
            customer_addresses,
            data_fields,
        ) = await self.newgas_service.get_customer_address(
            customer_addresses=newgas.get("customer").get("addresses")
        )
        if len(customer_addresses) > 1:
            return self._multiple_address(
                session=session,
                addresses=customer_addresses,
                fields=data_fields,
                **kwargs
            )
        return self._single_address(session, customer_addresses[0], **kwargs)

    def _single_address(self, session: dict, address: dict, **kwargs):
        """Serves the home menu"""
        session_id, newgas = session.get("id"), session.get("newgas")
        self.set_handler(method="_home_option", session_id=session_id)
        session = self.newgas_data(
            session_id,
            {"address": address, "deposits": newgas.get("customer").get("deposits")},
        )
        data, proceed = self.registered_user_menu(session_id, session.get("newgas"))
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return (
            self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)
            if proceed
            else self.ussd_end(menu=menu_text, session_id=session_id)
        )

    def _multiple_address(self, session: dict, addresses: list, fields: list, **kwargs):
        """Serves the home menu"""
        session_id, addresses, data_fields = session.get("id"), addresses, fields
        self.set_handler(method="_multiple_address_option", session_id=session_id)
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header="Welcome To NewGas!\nSelect delivery location:",
            options=addresses,
        )
        mapper = self.option_mapper(data=addresses, data_fields=data_fields)
        self.update_session(session_id, {"delivery_address_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _multiple_address_option(self, session: dict):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("delivery_address_mapper")
        if selected_option in mapper:
            return self._single_address(session, mapper.get(selected_option))
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return await self.ussd_retry(session_id=session_id, prompt="_home")

    async def _home_option(self, session: dict, **kwargs):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id, newgas = session.get("id"), session.get("newgas")
        session["handler"] = None
        if not session.get("base_option"):
            session["base_option"] = selected_option
        self.update_session(session_id=session_id, obj_in=session)
        self.newgas_data(
            session_id,
            {
                "active_order": await self.order_controller.get_active_order(
                    phone=newgas.get("customer").get("customer_phone"),
                    order=newgas.get("active_order"),
                )
            },
        )
        return await self.menu_option(
            session=session, option=session.get("base_option") or selected_option
        )

    async def menu_option(self, session: dict, option: str):
        """Serves the base menu for registered users"""
        session_id = session.get("id")
        case = session.get("case")
        menu_map = {
            "1": {
                "1": self.new_refill_controller.start,
                "2": self.previous_refill_controller.start,
                "3": self.order_controller.start,
                "4": self.customer_care_controller.start,
            },
            "2": {
                "1": self.previous_refill_controller.start,
                "2": self.order_controller.start,
                "3": self.customer_care_controller.start,
            },
            "3": {
                "1": self.new_refill_controller.start,
                "2": self.order_controller.start,
                "3": self.customer_care_controller.start,
            },
        }
        selected_menu = menu_map.get(case, {}).get(option)
        if selected_menu is None:
            self.update_session(session_id=session_id, obj_in={"base_option": None})
            return await self.ussd_retry(session_id=session_id, prompt="_home")
        return await selected_menu(
            session_id=session_id, telco_ussd_service=self.telco_ussd_service
        )

    async def execute(self, session_id: str, **kwargs):
        """Returns the appropriate menu"""
        session = self.get_session(session_id=session_id)
        if session.get("base_option"):
            return await self.menu_option(
                session=session, option=session.get("base_option")
            )
        return await super().execute(session_id=session_id)
