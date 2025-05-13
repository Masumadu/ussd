from app.core.service_interfaces import UssdServiceInterface
from app.models import UserModel
from app.services import NewgasService, RedisService

from ..base_menu_controller import BaseMenuController
from .customer_care_controller import CustomerCareController
from .deposit_controller import DepositController
from .new_refill_controller import NewRefillController
from .order_controller import OrderController
from .preivous_refill_controller import PreviousRefillController


class RegisteredUserController(BaseMenuController):
    """Serves the menu for registered users flow"""

    def __init__(
        self,
        deposit_controller: DepositController,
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
        self.deposit_controller = deposit_controller
        super().__init__(redis_service)

    def start(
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
            {"customer": self.newgas_service.get_customer_data(user.phone)},
        )
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        session_id, newgas = session.get("id"), session.get("newgas")
        customer_addresses, address_fields = self.newgas_service.get_customer_address(
            customer=newgas.get("customer")
        )
        customer_deposits, _ = self.deposit_controller.get_deposits(
            customer=newgas.get("customer")
        )
        session = self.newgas_data(session_id, {"deposits": customer_deposits})
        print(f"SEDeposit({session})\n\n")
        if len(customer_addresses) > 1:
            return self._multiple_address(
                session=session,
                addresses=customer_addresses,
                fields=address_fields,
                **kwargs,
            )
        return self._single_address(session, customer_addresses[0], **kwargs)

    def _single_address(self, session: dict, address: dict, **kwargs):
        """Serves the home menu"""
        print("this is the session now ", session, "\n\n")
        session_id, newgas = session.get("id"), session.get("newgas")
        self.set_handler(method="_home_option", session_id=session_id)
        session = self.newgas_data(
            session_id,
            {
                "address": address,
                "previous_order": self.order_controller.get_previous_order(
                    customer=newgas.get("customer"),
                    address_id=address.get("id"),
                    order=newgas.get("previous_order"),
                ),
            },
        )
        print(f"SEPREADDR({session})")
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
        session_id = session.get("id")
        self.set_handler(method="_multiple_address_option", session_id=session_id)
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header="Welcome To NewGas\nPlease select your delivery location",
            options=addresses,
        )
        mapper = self.option_mapper(data=addresses, data_fields=fields)
        self.update_session(session_id, {"delivery_address_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _multiple_address_option(self, session: dict):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("delivery_address_mapper")
        if selected_option in mapper:
            return self._single_address(
                self.reset_next(session_id), mapper.get(selected_option)
            )
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _home_option(self, session: dict, **kwargs):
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
                "active_order": self.order_controller.get_active_order(
                    customer=newgas.get("customer"),
                    address=newgas.get("address"),
                    order=newgas.get("active_order"),
                )
            },
        )
        return self.menu_option(
            session=session, option=session.get("base_option") or selected_option
        )

    def menu_option(self, session: dict, option: str):
        """Serves the base menu for registered users"""
        session_id = session.get("id")
        case = {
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
                "2": self.customer_care_controller.start,
            },
        }
        menus = case.get(session.get("case"))
        selected_menu = menus.get(option)
        if not selected_menu:
            self.update_session(session_id=session_id, obj_in={"base_option": None})
            return self.ussd_retry(session_id=session_id, prompt="_home")
        return selected_menu(
            session_id=session_id, telco_ussd_service=self.telco_ussd_service
        )

    def execute(self, session_id: str, **kwargs):
        """Returns the appropriate menu"""
        session = self.get_session(session_id=session_id)
        if session.get("base_option"):
            return self.menu_option(session=session, option=session.get("base_option"))
        return super().execute(session_id=session_id)
