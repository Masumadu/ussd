from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from app.services import NewgasService, RedisService
from app.utils import validate_phone

from ..base_menu_controller import BaseMenuController
from .order_controller import OrderController


class PaymentController(BaseMenuController):
    """Serves the menu for make payment flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        order_controller: OrderController,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.order_controller = order_controller
        super().__init__(redis_service)

    async def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for new order flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        newgas = session.get("newgas")
        self.newgas_data(
            session_id=session_id,
            obj_in={
                "outstanding_orders": await self.order_controller.outstanding_orders(
                    phone=newgas.get("customer").get("customer_phone"),
                    order=newgas.get("outstanding_orders"),
                )
            },
        )
        return await self.execute(session_id=session_id)

    async def _home(self, session: dict, **kwargs):
        """Serves the home menu for back operations"""
        session_id = session.get("id")
        newgas = session.get("newgas")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        outstanding_orders = newgas.get("outstanding_orders")
        if outstanding_orders:
            outstanding, fields = self.newgas_service.get_outstanding_orders(
                data=outstanding_orders
            )
            if len(outstanding) == 1:
                return await self._single_outstanding(
                    session=session, order=outstanding[0], **kwargs
                )
            else:
                return self._multiple_outstanding(
                    session_id=session_id,
                    outstandings=outstanding,
                    fields=fields,
                    **kwargs
                )
        msg = self.no_outstanding_order()
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=msg.get("header"), back=True
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _single_outstanding(self, session: dict, order: dict = None, **kwargs):
        """Serves the menu for single refill option"""
        session_id = session.get("id")
        newgas = session.get("newgas")
        self.stack_prompt(session_id, prompt="_home")
        self.set_handler(session_id=session_id, method="_single_outstanding_option")
        order = order or newgas.get("outstanding")
        msg = self.outstanding_confirmation(order=order)
        self.newgas_data(session_id, {"outstanding": order})
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=msg.get("header"), options=msg.get("options")
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _single_outstanding_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_single_outstanding")
            return await self._payment(session)
        elif selected_option == "2":
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#" and session.get("next"):
            return self.ussd_next(session_id=session_id, prompt="_single_outstanding")
        return await self.ussd_retry(
            session_id=session_id, prompt="_single_outstanding"
        )

    def _multiple_outstanding(
        self, session_id: str, outstandings: list, fields: list, **kwargs
    ):
        """Serves the menu for multiple deposit refill"""
        self.set_handler(session_id=session_id, method="_multiple_outstanding_option")
        msg = self.multiple_outstanding()
        mapper = self.option_mapper(data=outstandings, data_fields=fields)
        self.update_session(session_id, {"outstanding_mapper": mapper})
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=msg.get("header"),
            options=outstandings,
            back=True,
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _multiple_outstanding_option(self, session: dict):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("outstanding_mapper")
        if selected_option in mapper:
            menu_text = await self._single_outstanding(
                session=session, order=mapper.get(selected_option)
            )
            return self.ussd_proceed(menu=menu_text, session_id=session_id)
        elif selected_option == "0":
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#" and session.get("next"):
            return self.ussd_next(session_id=session_id, prompt="_home")
        return await self.ussd_retry(session_id=session_id, prompt="_home")

    async def _outstanding_confirmation_option(self, session: dict, **kwargs):
        """Handles the input on the refill confirmation menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_single_outstanding")
            return await self._payment(session_id)
        elif selected_option == "2":
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#" and session.get("next"):
            return self.ussd_next(session_id=session_id, prompt="_single_outstanding")
        return await self.ussd_retry(
            session_id=session_id, prompt="_single_outstanding"
        )

    async def _payment(self, session: dict, **kwargs):
        """Serves the menu for confirming refill"""
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_payment_option")
        msg = self.payment_option()
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=msg.get("header"),
            options=msg.get("options"),
            back=True,
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    async def _payment_option(self, session: dict):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return await self._initiate_payment(session=session)
        elif selected_option == "2":
            return await self._payment_number(session_id)
        elif selected_option == "0":
            return await self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#" and session.get("next"):
            return self.ussd_next(session_id=session_id, prompt="_payment")
        return await self.ussd_retry(session_id=session_id, prompt="_payment")

    async def _payment_number(self, session_id):
        self.set_handler(session_id=session_id, method="_payment_number_option")
        msg = self.payment_number()
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=msg.get("header"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id)

    async def _payment_number_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        try:
            _, phone = validate_phone(selected_option)
        except AppException.ValidationException:
            return self.ussd_end(menu="Wrong number format", session_id=session_id)
        else:
            return await self._initiate_payment(session, phone)

    async def _initiate_payment(self, session, payment_number: str = None, **kwargs):
        """Serves the menu for confirming refill"""
        session_id = session.get("id")
        newgas = session.get("newgas")
        number = payment_number or session.get("phone")
        order = newgas.get("outstanding")
        self.stack_prompt(session_id=session_id, prompt="_single_outstanding")
        msg = self.payment_initiation(order)
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=msg.get("header")
        )
        await self.newgas_service.make_payment(
            customer_id=newgas.get("customer_id"),
            order_id=order.get("id"),
            phone=number,
        )
        return self.ussd_end(menu=menu_text, session_id=session_id)
