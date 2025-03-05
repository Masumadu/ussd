from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from app.services import NewgasService, RedisService

from .base_menu_controller import BaseMenuController
from .deposit_controller import DepositController
from .order_controller import OrderController
from .refill_controller import RefillController


class NewRefillController(BaseMenuController):
    """Serves the menu for new order flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        order_controller: OrderController,
        deposit_controller: DepositController,
        refill_controller: RefillController,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.order_controller = order_controller
        self.deposit_controller = deposit_controller
        self.refill_controller = refill_controller
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for new order flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id,
            {
                "time_slot": self.get_time_slot(
                    user_id=session.get("newgas").get("user_id"),
                    phone=session.get("newgas").get("phone"),
                    time_slot=session.get("newgas").get("time_slot"),
                ),
                "order_type": "refill",
            },
        )
        return self.execute(session_id=session_id)

    def get_time_slot(self, user_id: str, phone: str, time_slot: dict):
        """Handles ussd callback to NewGas for user's active order"""
        try:
            if not time_slot:
                return self.newgas_service.get_regular_delivery_time_slot(
                    user_id=user_id, phone=phone
                )
            return time_slot
        except AppException.BadRequestException:
            return False

    def base_menu(self, session: dict, **kwargs):
        """Serves the base menu for back operations"""
        session["base_option"] = None
        session = self.update_session(session_id=session.get("id"), obj_in=session)
        header, options = self.registered_user_menu().values()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=header,
            options=options,
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"))

    def _home(self, session: dict, **kwargs):
        """Serves the home menu for back operations"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        self.set_handler(session_id=session_id, method="_home_option")
        if not session.get("newgas", {}).get("active_order"):
            customer_addresses, data_fields = self.newgas_service.get_customer_address(
                phone=session.get("newgas").get("phone")
            )
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header="Select your preferred delivery location",
                options=customer_addresses,
                back=True,
            )
            mapper = self.option_mapper(
                data=customer_addresses, data_fields=data_fields
            )
            self.update_session(session_id, {"delivery_address_mapper": mapper})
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
        mapper = session.get("delivery_address_mapper")
        if selected_option in mapper:
            session = self.newgas_data(
                session_id, {"address": mapper.get(selected_option)}
            )
            return self._refill(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _refill(self, session: dict, **kwargs):
        """Serves the base menu for refill"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_home")
        (
            customer_deposits,
            deposit_fields,
        ) = self.deposit_controller.deposit_cylinders(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
            address_id=session.get("newgas").get("address").get("id"),
        )
        if customer_deposits:
            if len(customer_deposits) == 1:
                refill_cylinder = self.refill_controller.refill(
                    user_id=session.get("newgas").get("user_id"),
                    phone=session.get("newgas").get("phone"),
                    deposit=customer_deposits[0],
                )
                session = self.newgas_data(
                    session.get("id"), {"exchange_cylinder": customer_deposits[0]}
                )
                menu_text = self._single_refill(session, refill_cylinder)
            else:
                menu_text = self._multiple_deposits_refill(
                    session=session,
                    deposits=customer_deposits,
                    deposit_fields=deposit_fields,
                )
        else:
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=self.deposit_not_found().get("header"),
                back=True,
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _multiple_deposits_refill(
        self, session: dict, deposits: list, deposit_fields: list
    ):
        """Serves the menu for multiple deposit refill"""
        self.set_handler(
            session_id=session.get("id"), method="_refill_deposit_cylinders"
        )
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header="Please select which deposit to refill",
            options=deposits,
            back=True,
        )
        mapper = self.option_mapper(data=deposits, data_fields=deposit_fields)
        self.update_session(session.get("id"), {"refill_deposit_mapper": mapper})
        return menu_text

    def _single_refill(self, session: dict, refill: dict):
        """Serves the menu for single refill option"""
        self.set_handler(
            session_id=session.get("id"), method="_refill_confirmation_option"
        )
        newgas_cylinder = self.refill_controller.refill_cylinder_cost_details(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
            newgas_cylinder=refill,
            exchange_cylinder=session.get("newgas").get("exchange_cylinder"),
        )
        header, options = self.refill_controller.summary(
            newgas_cylinder=newgas_cylinder,
            delivery=session.get("newgas").get("delivery"),
        )
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=header, options=options, back=True
        )
        self.newgas_data(session.get("id"), {"newgas_cylinder": newgas_cylinder})
        return menu_text

    def _refill_deposit_cylinders(self, session: dict):
        """Handles the input on the multiple deposit menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("refill_deposit_mapper")
        if selected_option in mapper:
            self.stack_prompt(session_id, prompt="_refill")
            session = self.newgas_data(
                session_id, {"exchange_cylinder": mapper.get(selected_option)}
            )
            return self._refill_deposit(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_refill")
        return self.ussd_retry(session_id=session_id, prompt="_refill")

    def _refill_deposit(self, session, **kwargs):
        """Serves the menu for refill"""
        session_id = session.get("id")
        refill_deposit = session.get("newgas").get("exchange_cylinder")
        refill_cylinder = self.refill_controller.refill(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
            deposit=refill_deposit,
        )
        menu_text = self._single_refill(session, refill_cylinder)
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _refill_confirmation(self, session, **kwargs):
        """Serves the menu for confirming refill"""
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_refill_confirmation_option")
        newgas_data = session.get("newgas")
        header, options = self.refill_controller.summary(
            newgas_cylinder=newgas_data.get("newgas_cylinder"),
            delivery=newgas_data.get("delivery"),
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=header, options=options, back=True
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _refill_confirmation_option(self, session: dict):
        """Handles the input on the refill confirmation menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_refill_confirmation")
            return self._place_order(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_refill_confirmation")
        return self.ussd_retry(session_id=session_id, prompt="_refill_confirmation")

    def _place_order(self, session: dict):
        """Handles input on the payment gateway"""
        newgas_order = self.order_controller.newgas_order(session)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=f"Order Successfully Placed, Thank You!\nOrder ID: {newgas_order.get('reference')}\nInvoice Number: {newgas_order.get('invoice_number')}\nOrder Status: {newgas_order.get('status')}\nPin: {newgas_order.get('pin')}",  # noqa
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
