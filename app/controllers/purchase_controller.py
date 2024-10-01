from app.core.service_interfaces import UssdServiceInterface
from app.services import NewgasService, RedisService

from .deposit_controller import DepositController
from .order_controller import OrderController
from .payment_controller import PaymentController
from .refill_controller import RefillController


class PurchaseController(PaymentController):
    """Serves order callbacks"""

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
        super().__init__(redis_service, newgas_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        session = self.update_session(session_id=session.get("id"), obj_in=session)
        return self.ussd_proceed(
            menu=self.registered_user_menu(session_id=session.get("id")),
            session_id=session.get("id"),
        )

    def _home(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        self.set_handler(session_id=session_id, method="_home_option")
        pending_deposit = self.deposit_controller.pending_order(
            user_id=session.get("user_id"), phone=session.get("phone")
        )
        self.update_session(
            session_id=session_id, obj_in={"pending_order": pending_deposit}
        )
        menu_text, _ = self.dynamic_menu_option(
            header="select your preferred order",
            options=["make deposit", "refill", "upgrade"],
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _home_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.update_session(session_id, {"deposit": True})
            return self._delivery_address(session=session)
        elif selected_option == "2":
            self.update_session(session_id, {"refill": True})
            return self._delivery_address(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _delivery_address(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_home")
        self.set_handler(session_id=session_id, method="_delivery_address_option")
        customer_addresses, data_fields = self.newgas_service.get_customer_address(
            session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            header="select your preferred delivery location",
            options=customer_addresses,
            mapped_fields=data_fields,
        )
        self.update_session(session_id, {"delivery_address_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _delivery_address_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("delivery_address_mapper")
        if selected_option in mapper:
            session = self.newgas_data(
                session_id, {"address": mapper.get(selected_option)}
            )
            if session.get("deposit"):
                return self._deposit(session)
            elif session.get("refill"):
                return self._refill(session)
            return self._cylinder_deposit(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_delivery_address")

    def _deposit(self, session: dict, **kwargs):
        if not session.get("pending_order"):
            self.stack_prompt(session_id=session.get("id"), prompt="_delivery_address")
            self.set_handler(session_id=session.get("id"), method="_deposit_option")
            header, options = self.deposit_controller.home()
            menu_text, _ = self.dynamic_menu_option(header=header, options=options)
        else:
            menu_text = {"header": "Your current order is still pending", "0": "Back"}
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _deposit_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.newgas_data(session_id, {"order_type": "new"})
            return self._cash_deposit(session=session)
        elif selected_option == "2":
            self.newgas_data(session_id, {"order_type": "exchange"})
            return self._cylinder_deposit(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_deposit")

    def _cash_deposit(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_deposit")
        self.set_handler(session_id=session_id, method="_cash_deposit_option")
        header, options, data_fields = self.deposit_controller.cash(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            header=header, options=options, mapped_fields=data_fields
        )
        self.update_session(session_id, {"cash_cylinder": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cash_deposit_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("cash_cylinder")
        if selected_option in mapper:
            self.newgas_data(
                session_id, {"newgas_cylinder": mapper.get(selected_option)}
            )
            self.stack_prompt(session_id, prompt="_cash_deposit")
            return self._delivery_type(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_cash_deposit")

    def _cylinder_deposit(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_deposit")
        self.set_handler(session_id=session_id, method="_cylinder_deposit_option")
        header, options, data_fields = self.deposit_controller.cylinder(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            header=header, options=options, mapped_fields=data_fields
        )
        self.update_session(session_id, {"exchange_cylinder": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cylinder_deposit_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("exchange_cylinder")
        if selected_option in mapper:
            self.newgas_data(
                session_id, {"exchange_cylinder": mapper.get(selected_option)}
            )
            return self._cylinder_exchange(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_cylinder_deposit")

    def _cylinder_exchange(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_cylinder_deposit")
        self.set_handler(session_id=session_id, method="_cylinder_exchange_option")
        _, options, data_fields = self.deposit_controller.cash(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            header="select your preferred cylinder size",
            options=options,
            mapped_fields=data_fields,
        )
        self.update_session(session_id, {"newgas_cylinder": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cylinder_exchange_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("newgas_cylinder")
        if selected_option in mapper:
            self.newgas_data(
                session_id, {"newgas_cylinder": mapper.get(selected_option)}
            )
            self.stack_prompt(session_id, prompt="_cylinder_exchange")
            return self._delivery_type(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_cylinder_exchange")

    def _delivery_type(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_delivery_type_option")
        delivery_types, data_fields = self.newgas_service.get_delivery_type(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            header="chose your preferred delivery option",
            options=delivery_types,
            mapped_fields=data_fields,
        )
        self.update_session(session_id, {"delivery_type_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _delivery_type_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("delivery_type_mapper")
        if selected_option in mapper:
            data = mapper.get(selected_option)
            self.newgas_data(session_id, {"delivery": data})
            if "normal" in data.get("label"):
                return self._regular_delivery(session=session)
            else:
                session = self.update_session(
                    session_id, {"express": data.get("description")}
                )
                return self._express_delivery(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="deposit_delivery")

    def _regular_delivery(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_delivery_type")
        self.set_handler(session_id=session_id, method="_regular_delivery_option")
        time_slots, data_fields = self.newgas_service.get_regular_delivery_time_slots(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            header="order will be delivered within the next 24 hours. please select your preferred time slot.",  # noqa
            options=time_slots,
            mapped_fields=data_fields,
        )
        self.update_session(session_id, {"regular_delivery_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _regular_delivery_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("regular_delivery_mapper")
        if selected_option in mapper:
            self.newgas_data(
                session_id, {"delivery_option": mapper.get(selected_option)}
            )
            self.stack_prompt(session_id, prompt="_regular_delivery")
            return self._deposit_confirmation(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_regular_delivery")

    def _express_delivery(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_delivery_type")
        self.set_handler(session_id=session_id, method="_express_delivery_option")
        menu_text, _ = self.dynamic_menu_option(
            header=session.get("express"),
            options=["confirm"],
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _express_delivery_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id, prompt="_express_delivery")
            return self._deposit_confirmation(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_express_delivery")

    def _deposit_confirmation(self, session, **kwargs):
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_deposit_confirmation_option")
        newgas_data = session.get("newgas")
        header, options = self.deposit_controller.confirm(
            data={
                "cylinder_id": newgas_data.get("newgas_cylinder").get("id"),
                "order_type": newgas_data.get("order_type"),
                "user_id": newgas_data.get("user_id"),
                "phone": newgas_data.get("phone"),
                "delivery_cost": newgas_data.get("delivery").get("cost"),
                "label": newgas_data.get("newgas_cylinder").get("label"),
            }
        )
        menu_text, _ = self.dynamic_menu_option(header=header, options=options)
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _deposit_confirmation_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        newgas_data = session.get("newgas")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_deposit_confirmation")
            newgas_order = self.newgas_service.place_order(
                data=newgas_data,
                user_id=newgas_data.get("user_id"),
                phone=newgas_data.get("phone"),
            )
            session = self.newgas_data(session_id, {"order": newgas_order})
            order_log = self.order_controller.log_order(
                data={
                    "user_id": session.get("user_id"),
                    "type": newgas_data.get("order_type"),
                    "payable_amount": newgas_order.get("payable_amount"),
                    "newgas_order": newgas_order.get("order_id"),
                }
            )
            self.order_controller.log_order_item(
                data={
                    "user_id": session.get("user_id"),
                    "order_id": order_log.id,
                    "cylinder_id": newgas_order.get("cylinder_id"),
                    "material_type": newgas_data.get("newgas_cylinder").get("material"),
                    "measuring_unit": newgas_data.get("newgas_cylinder").get("unit"),
                    "weight": newgas_data.get("newgas_cylinder").get("size"),
                    "quantity": newgas_data.get("quantity"),
                }
            )
            self.order_controller.log_order_delivery(
                data={
                    "user_id": session.get("user_id"),
                    "order_id": order_log.id,
                    "type": newgas_data.get("delivery").get("type"),
                    "time_slot": newgas_data.get("delivery_option", {}).get("label"),
                    "newgas_order_delivery": newgas_order.get("delivery_id"),
                }
            )
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_deposit_confirmation")

    def _refill(self, session: dict, **kwargs):
        session_id = session.get("id")
        if not session.get("pending_orders"):
            self.stack_prompt(session_id=session_id, prompt="_delivery_address")
            self.set_handler(session_id=session_id, method="_refill_option")
            header, options, _ = self.refill_controller.refill(
                user_id=session.get("newgas").get("user_id"),
                phone=session.get("newgas").get("phone"),
            )
            menu_text, _ = self.dynamic_menu_option(header=header, options=options)
        else:
            menu_text = {"header": "Your current order is still pending", "0": "Back"}
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _refill_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.newgas_data(session_id, {"order_type": "new"})
            return self._cash_deposit(session=session)
        elif selected_option == "2":
            self.newgas_data(session_id, {"order_type": "exchange"})
            return self._cylinder_deposit(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_deposit")
