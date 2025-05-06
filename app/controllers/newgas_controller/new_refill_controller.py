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

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for new order flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        newgas = session.get("newgas")
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id,
            {
                "order_type": OrderTypeEnum.refill.value,
                "delivery": self.newgas_service.get_regular_delivery(
                    customer=newgas.get("customer")
                ),
            },
        )
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        """Serves the home menu for back operations"""
        session_id, newgas = session.get("id"), session.get("newgas")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        active_order = newgas.get("active_order")
        if not active_order:
            return self._refill(session)
        else:
            self.set_handler(session_id=session_id, method="_home_option")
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
        session_id = session.get("id")
        if selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_home")
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _refill(self, session: dict, **kwargs):
        """Serves the base menu for refill"""
        session_id, newgas = session.get("id"), session.get("newgas")
        refill_cylinders, data_fields = self.refill_controller.get_refill_cylinders(
            customer=newgas.get("customer"), address=newgas.get("address")
        )
        if refill_cylinders:
            if len(refill_cylinders) == 1:
                menu_text = self._single_refill(session, refill_cylinders[0])
            else:
                menu_text = self._multiple_refill(
                    session=session,
                    deposits=refill_cylinders,
                    deposit_fields=data_fields,
                )
            return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)
        data = self.refill_cylinder_not_found(
            gp_address=newgas.get("address").get("label")
        )
        return self.ussd_end(menu=data.get("header"), session_id=session_id)

    def _multiple_refill(self, session: dict, deposits: list, deposit_fields: list):
        """Serves the menu for multiple deposit refill"""
        self.set_handler(session_id=session.get("id"), method="_refill_cylinders")
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header="Please select which size to refill",
            options=deposits,
            back=True,
        )
        mapper = self.option_mapper(data=deposits, data_fields=deposit_fields)
        self.update_session(session.get("id"), {"refill_cylinder_mapper": mapper})
        return menu_text

    def _single_refill(self, session: dict, refill: dict):
        """Serves the menu for single refill option"""
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_refill_confirmation_option")
        self.stack_prompt(session_id, prompt="_refill")
        session = self.newgas_data(session_id, {"cylinder": refill})
        order = self.order_controller.place_order(session)
        header, options = self.refill_controller.summary(
            cylinders=[refill], order_detail=order
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=header,
            options=options,
            back=True,
        )
        return menu_text

    def _refill_cylinders(self, session: dict):
        """Handles the input on the multiple deposit menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("refill_cylinder_mapper")
        if selected_option in mapper:
            menu_text = self._single_refill(session, mapper.get(selected_option))
            return self.ussd_proceed(menu=menu_text, session_id=session_id)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_refill")
        return self.ussd_retry(session_id=session_id, prompt="_refill")

    def _refill_confirmation_option(self, session: dict):
        """Handles the input on the refill confirmation menu"""
        selected_option = session.get("current_input")
        session_id, newgas = session.get("id"), session.get("newgas")
        if selected_option == "1":
            order = self.order_controller.confirm_order(newgas_data=newgas)
            data = self.registered_user_order_details(
                order=order, cylinders=[newgas.get("cylinder")]
            )
            menu_text = self.dynamic_menu_option(
                session_id=session.get("id"), header=data.get("header")
            )
            return self.ussd_end(session_id=session.get("id"), menu=menu_text)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_refill_confirmation")
        return self.ussd_retry(session_id=session_id, prompt="_refill_confirmation")
