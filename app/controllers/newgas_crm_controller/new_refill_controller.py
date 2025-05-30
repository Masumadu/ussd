from app.constants import OrderTypeEnum
from app.core.service_interfaces import UssdServiceInterface
from app.services import NewgasService, RedisService

from ..base_menu_controller import BaseMenuController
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

    async def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for new order flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        newgas = session.get("newgas")
        self.newgas_data(
            session_id,
            {
                "active_order": await self.order_controller.get_active_order(
                    phone=newgas.get("customer").get("customer_phone"),
                    order=newgas.get("active_order"),
                ),
                "order_type": OrderTypeEnum.new.value,
            },
        )
        return await self.execute(session_id=session_id)

    async def _home(self, session: dict, **kwargs):
        """Serves the home menu for back operations"""
        session_id, newgas = session.get("id"), session.get("newgas")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        active_order = newgas.get("active_order")
        if not active_order:
            return await self._refill(session)
        else:
            self.set_handler(session_id=session_id, method="_home_option")
            data = self.registered_user_active_order(active_order.get("reference"))
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=data.get("header"),
                back=True,
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _home_option(self, session: dict):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "0":
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return await self.ussd_retry(session_id=session_id, prompt="_home")

    async def _refill(self, session: dict, **kwargs):
        """Serves the base menu for refill"""
        session_id, newgas = session.get("id"), session.get("newgas")
        (
            customer_deposits,
            deposit_fields,
        ) = await self.deposit_controller.deposit_cylinders(data=newgas.get("customer"))
        if len(customer_deposits) == 1:
            refill_cylinder = await self.refill_controller.refill(
                deposit=customer_deposits[0]
            )
            session = self.newgas_data(
                session.get("id"), {"exchange_cylinder": customer_deposits[0]}
            )
            menu_text, proceed = await self._single_refill(session, refill_cylinder)
        elif len(customer_deposits) > 1:
            menu_text, proceed = self._multiple_deposits_refill(
                session=session,
                deposits=customer_deposits,
                deposit_fields=deposit_fields,
            )
        else:
            menu_text, proceed = (
                self.dynamic_menu_option(
                    session_id=session_id,
                    header="Cylinder for your deposit not available now. Check back later. Thank You!",  # noqa
                ),
                False,
            )
        return (
            self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)
            if proceed
            else self.ussd_end(menu=menu_text, session_id=session_id)
        )

    def _multiple_deposits_refill(
        self, session: dict, deposits: list, deposit_fields: list
    ):
        """Serves the menu for multiple deposit refill"""
        self.set_handler(
            session_id=session.get("id"), method="_refill_deposit_cylinders"
        )
        menu_text, proceed = (
            self.dynamic_menu_option(
                session_id=session.get("id"),
                header="Select Refill Size:",
                options=deposits,
                back=True,
            ),
            True,
        )
        mapper = self.option_mapper(data=deposits, data_fields=deposit_fields)
        self.update_session(session.get("id"), {"refill_deposit_mapper": mapper})
        return menu_text, proceed

    async def _single_refill(self, session: dict, refill: dict):
        """Serves the menu for single refill option"""
        session_id, address = session.get("id"), session.get("newgas").get("address")
        self.set_handler(
            session_id=session.get("id"), method="_refill_confirmation_option"
        )
        if refill:
            newgas_cylinder = await self.refill_controller.refill_cylinder_cost_details(
                newgas_cylinder=refill
            )
            header, options = self.refill_controller.summary(products=newgas_cylinder)
            menu_text, proceed = (
                self.dynamic_menu_option(
                    session_id=session_id,
                    header=header
                    or self.refill_cylinder_not_found(address.get("address_code")).get(
                        "header"
                    ),
                    options=options,
                    back=True,
                ),
                True,
            )
            self.newgas_data(session.get("id"), {"newgas_cylinder": newgas_cylinder})
        else:
            data = self.refill_cylinder_not_found(address.get("address_code"))
            menu_text, proceed = data.get("header"), False
        return menu_text, proceed

    async def _refill_deposit_cylinders(self, session: dict):
        """Handles the input on the multiple deposit menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("refill_deposit_mapper")
        if selected_option in mapper:
            self.stack_prompt(session_id, prompt="_refill")
            session = self.newgas_data(
                session_id, {"exchange_cylinder": mapper.get(selected_option)}
            )
            return await self._refill_deposit(session=session)
        elif selected_option == "0":
            print(session)
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_refill")
        return await self.ussd_retry(session_id=session_id, prompt="_refill")

    async def _refill_deposit(self, session, **kwargs):
        """Serves the menu for refill"""
        session_id = session.get("id")
        refill_deposit = session.get("newgas").get("exchange_cylinder")
        refill_cylinder = await self.refill_controller.refill(deposit=refill_deposit)
        menu_text, proceed = await self._single_refill(session, refill_cylinder)
        return (
            self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)
            if proceed
            else self.ussd_end(menu=menu_text, session_id=session_id)
        )

    async def _refill_confirmation(self, session, **kwargs):
        """Serves the menu for confirming refill"""
        session_id, newgas = session.get("id"), session.get("newgas")
        address = newgas.get("address")
        self.set_handler(session_id=session_id, method="_refill_confirmation_option")
        header, options = self.refill_controller.summary(
            products=newgas.get("newgas_cylinder"),
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=header
            or self.refill_cylinder_not_found(address.get("address_code")).get(
                "header"
            ),
            options=options,
            back=True,
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _refill_confirmation_option(self, session: dict):
        """Handles the input on the refill confirmation menu"""
        selected_option = session.get("current_input")
        session_id, newgas = session.get("id"), session.get("newgas")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_refill_confirmation")
            return await self._place_order(
                session=session, cylinder=newgas.get("newgas_cylinder")
            )
        elif selected_option == "0":
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_refill_confirmation")
        return await self.ussd_retry(
            session_id=session_id, prompt="_refill_confirmation"
        )

    async def _place_order(self, session: dict, cylinder: list):
        """Handles input on the payment gateway"""
        newgas_order = await self.order_controller.newgas_crm_order(session)
        data = self.registered_user_order_details(newgas_order, cylinder)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=data.get("header")
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
