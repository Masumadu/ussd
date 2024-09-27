from decimal import Decimal

from app.constants import ORDER_TYPE
from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from app.repositories import (
    UserDepositRepository,
    UserOrderDeliveryRepository,
    UserOrderItemRepository,
    UserOrderRepository,
    UserRepository,
)
from app.services import NewgasService, RedisService

from .payment_controller import PaymentController


class DepositController(PaymentController):
    """Serves deposit callbacks"""

    def __init__(
        self,
        user_repository: UserRepository,
        redis_service: RedisService,
        newgas_service: NewgasService,
        user_order_repository: UserOrderRepository,
        user_order_item_repository: UserOrderItemRepository,
        user_deposit_repository: UserDepositRepository,
        user_order_delivery_repository: UserOrderDeliveryRepository,
    ):
        self.user_repository = user_repository
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.user_order_repository = user_order_repository
        self.user_order_item_repository = user_order_item_repository
        self.user_deposit_repository = user_deposit_repository
        self.user_order_delivery_repository = user_order_delivery_repository
        super().__init__(redis_service, newgas_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        session["base_option"] = None
        self.update_session(session_id=session.get("id"), obj_in=session)
        return self.ussd_proceed(
            session_id=session.get("id"),
            menu=self.registered_user_menu(session_id=session.get("id")),
        )

    def _home(self, session: dict, **kwargs):
        self.stack_prompt(session_id=session.get("id"), prompt="base_menu")
        self.set_handler(session_id=session.get("id"), method="_home_option")
        menu_text = {
            "header": "Select your preferred deposit:",
            "1": "Cash Deposit",
            "2": "Cylinder Deposit",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._cash_deposit(session=session)
        elif selected_option == "2":
            return self._cylinder_deposit(session=session)
        elif selected_option == "0":
            self.set_handler(session_id=session_id, method="_home")
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _active_order(self, user_id: str, phone: str):
        try:
            order = self.user_order_repository.find(
                {"user_id": user_id, "is_current": True}
            )
            newgas_order = self.newgas_service.get_order_details(
                order_id=str(order.newgas_order),
                user_id=str(order.user_id),
                phone=phone,
            )
            if newgas_order.get("status") == "delivered":
                order = self.user_order_repository.update_by_id(
                    obj_id=order.id, obj_in={"is_current": False}
                )
            return order.is_current
        except AppException.NotFoundException:
            return None

    def _cash_deposit(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.newgas_service.customer_deposits(
            user_id=session.get("user_id"), phone=session.get("phone")
        )
        self.newgas_service.get_refill_cylinders(
            user_id=session.get("user_id"), phone=session.get("phone")
        )
        if not self._active_order(session.get("user_id"), phone=session.get("phone")):
            self.stack_prompt(session_id=session_id, prompt="_home")
            self.set_handler(session_id=session_id, method="_cash_deposit_option")
            (
                newgas_cylinders,
                data_fields,
            ) = self.newgas_service.get_cash_deposit_cylinders(
                user_id=session.get("user_id"), phone=session.get("phone")
            )
            menu_text, mapper = self.dynamic_menu_option(
                menu={
                    "header": "Cash deposit is the monetary value paid for the cylinder. Select your preferred cylinder size."  # noqa
                },
                options=newgas_cylinders,
                data_fields=data_fields,
            )
            self.update_session(session_id, {"cylinder_mapper": mapper})
            self.newgas_data(session_id, {"order_type": "new"})
        else:
            menu_text = {"header": "Your current order is still pending", "0": "Back"}
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cash_deposit_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("cylinder_mapper")
        if selected_option in mapper:
            self.newgas_data(session_id, {"cylinder": mapper.get(selected_option)})
            return self._delivery_address(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_cash_deposit")

    def _cylinder_deposit(self, session: dict, **kwargs):
        session_id = session.get("id")
        if not self._active_order(session.get("user_id"), session.get("phone")):
            self.stack_prompt(session_id=session_id, prompt="_home")
            self.set_handler(session_id=session_id, method="_cylinder_deposit_option")
            (
                newgas_cylinders,
                data_fields,
            ) = self.newgas_service.get_cylinder_deposit_cylinders(
                user_id=session.get("user_id"), phone=session.get("phone")
            )
            menu_text, mapper = self.dynamic_menu_option(
                menu={
                    "header": "Select your preferred cylinder size to use as deposit:"
                },
                options=newgas_cylinders,
                data_fields=data_fields,
            )
            self.update_session(session_id, {"cylinder_mapper": mapper})
            self.newgas_data(session_id, {"order_type": "exchange"})
        else:
            menu_text = {"header": "Your current order is still pending", "0": "Back"}
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cylinder_deposit_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("cylinder_mapper")
        if selected_option in mapper:
            self.newgas_data(session_id, {"cylinder": mapper.get(selected_option)})
            return self._delivery_address(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_cash_deposit")

    def _delivery_address(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_cash_deposit")
        self.set_handler(session_id=session_id, method="_delivery_address_option")
        customer_addresses, data_fields = self.newgas_service.get_customer_address(
            session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            menu={"header": "Select your preferred delivery location."},
            options=customer_addresses,
            data_fields=data_fields,
        )
        self.update_session(session_id, {"delivery_address_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _delivery_address_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("delivery_address_mapper")
        if selected_option in mapper:
            self.newgas_data(session_id, {"address": mapper.get(selected_option)})
            return self._preferred_delivery(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_delivery_address")

    def _preferred_delivery(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_delivery_address")
        self.set_handler(session_id=session_id, method="_preferred_delivery_option")
        delivery_types, data_fields = self.newgas_service.get_delivery_type(
            user_id=session.get("user_id"), phone=session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            menu={"header": "Chose your preferred delivery option:"},
            options=delivery_types,
            data_fields=data_fields,
        )
        self.update_session(session_id, {"delivery_type_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _preferred_delivery_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("delivery_type_mapper")
        if selected_option in mapper:
            data = mapper.get(selected_option)
            self.newgas_data(session_id, {"delivery": data})
            if "normal" in data.get("label"):
                return self._regular_delivery(session=session)
            else:
                return self._express_delivery(session=session, data=data)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_preferred_delivery")

    def _regular_delivery(self, session: dict, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_preferred_delivery")
        self.set_handler(session_id=session_id, method="_regular_delivery_option")
        time_slots, data_fields = self.newgas_service.get_regular_delivery_time_slots(
            user_id=session.get("user_id"), phone=session.get("phone")
        )
        menu_text, mapper = self.dynamic_menu_option(
            menu={"header": "Please select a time slot"},
            options=time_slots,
            data_fields=data_fields,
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
            return self._deposit_confirmation(session, prompt="_regular_delivery")
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_regular_delivery")

    def _express_delivery(self, session: dict, data, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_preferred_delivery")
        self.set_handler(session_id=session_id, method="_express_delivery_option")
        menu_text, _ = self.dynamic_menu_option(
            menu={"header": data.get("description")},
            options=[{"label": "Confirm"}],
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _express_delivery_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            return self._deposit_confirmation(session, prompt="_express_delivery")
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(session_id=session_id, prompt="_express_delivery")

    def _deposit_confirmation(self, session, **kwargs):
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt=kwargs.pop("prompt"))
        self.set_handler(session_id=session_id, method="_deposit_confirmation_option")
        newgas_data = session.get("newgas")
        cylinder_id = newgas_data.get("cylinder").get("id")
        label = newgas_data.get("cylinder").get("label")
        deposit_cost_details, data_fields = self.newgas_service.order_cost_details(
            cylinder=cylinder_id,
            type_=newgas_data.get("order_type"),
            user_id=session.get("user_id"),
            phone=session.get("phone"),
        )
        dep_cost = Decimal(deposit_cost_details.get("deposit_cost"))
        gas_cost = Decimal(deposit_cost_details.get("gas_cost"))
        delivery_cost = Decimal(newgas_data.get("delivery").get("cost"))
        menu_text = {
            "header": [
                f"Deposit Cost: {label} | GHS {dep_cost}",
                f"Gas Cost: GHS {gas_cost}",
                f"Delivery Charge: GHS {delivery_cost}",
                f"Total Cost: GHS {sum((dep_cost, gas_cost, delivery_cost))}",
            ],
            "1": "Confirm Order",
            "0": "Back",
        }
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _deposit_confirmation_option(self, session: dict):
        selected_option = session.get("current_input")
        session_id = session.get("id")
        newgas_data = session.get("newgas")
        if selected_option == "1":
            newgas_order = self.newgas_service.place_order(
                data=newgas_data,
                user_id=session.get("user_id"),
                phone=session.get("phone"),
            )
            self.stack_prompt(
                session_id=session_id, prompt=session.get("service_prompts")[-1]
            )
            self.update_session(session_id, {"newgas": {"order": newgas_order}})
            order = self.user_order_repository.create(
                obj_in={
                    "user_id": session.get("user_id"),
                    "type": ORDER_TYPE.get(newgas_data.get("order_type")),
                    "payable_amount": newgas_order.get("payable_amount"),
                    "newgas_order": newgas_order.get("order_id"),
                }
            )
            self.user_order_item_repository.create(
                obj_in={
                    "user_id": session.get("user_id"),
                    "order_id": order.id,
                    "cylinder_id": newgas_order.get("cylinder_id"),
                    "material_type": newgas_data.get("cylinder").get("material"),
                    "measuring_unit": newgas_data.get("cylinder").get("unit"),
                    "weight": newgas_data.get("cylinder").get("size"),
                    "quantity": newgas_order.get("quantity"),
                }
            )
            self.user_order_delivery_repository.create(
                obj_in={
                    "user_id": session.get("user_id"),
                    "order_id": order.id,
                    "type": newgas_data.get("delivery").get("type"),
                    "time_slot": newgas_data.get("delivery_option", {}).get("label"),
                    "newgas_order_delivery": newgas_order.get("delivery_id"),
                }
            )
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        else:
            return self.ussd_retry(
                session_id=session_id, prompt="_deposit_confirmation"
            )
