from app.core.service_interfaces import UssdServiceInterface
from app.services import NewgasService, RedisService

from .deposit_controller import DepositController
from .order_controller import OrderController
from .payment_controller import PaymentController
from .refill_controller import RefillController
from .upgrade_controller import UpgradeController


class PurchaseController(PaymentController):
    """Serves the menu for new order flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        order_controller: OrderController,
        deposit_controller: DepositController,
        refill_controller: RefillController,
        upgrade_controller: UpgradeController,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.order_controller = order_controller
        self.deposit_controller = deposit_controller
        self.refill_controller = refill_controller
        self.upgrade_controller = upgrade_controller
        super().__init__(redis_service, newgas_service, order_controller)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for new order flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        pending_order = self.order_controller.get_active_order(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        self.update_session(
            session_id=session_id, obj_in={"active_order": pending_order}
        )
        return self.execute(session_id=session_id)

    def base_menu(self, session: dict, **kwargs):
        """Serves the base menu for back operations"""
        session["base_option"] = None
        session = self.update_session(session_id=session.get("id"), obj_in=session)
        data = self.registered_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"))

    def _home(self, session: dict, **kwargs):
        """Serves the home menu for back operations"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="base_menu")
        self.set_handler(session_id=session_id, method="_home_option")
        if not session.get("active_order"):
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header="Select your preferred order",
                options=["Make Deposit", "Refill", "Upgrade"],
                back=True,
            )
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
        if selected_option == "1":
            self.update_session(session_id, {"order_type": "deposit"})
            return self._delivery_address(session=session)
        elif selected_option == "2":
            self.update_session(session_id, {"order_type": "refill"})
            return self._delivery_address(session=session)
        elif selected_option == "3":
            self.update_session(session_id, {"order_type": "upgrade"})
            return self._delivery_address(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_home")

    def _delivery_address(self, session: dict, **kwargs):
        """Serves the menu for delivery addresses"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_home")
        self.set_handler(session_id=session_id, method="_delivery_address_option")
        customer_addresses, data_fields = self.newgas_service.get_customer_address(
            phone=session.get("newgas").get("phone")
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header="Select your preferred delivery location",
            options=customer_addresses,
            back=True,
        )
        mapper = self.option_mapper(data=customer_addresses, data_fields=data_fields)
        self.update_session(session_id, {"delivery_address_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _delivery_address_option(self, session: dict):
        """Handles the input on the delivery address menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("delivery_address_mapper")
        if selected_option in mapper:
            session = self.newgas_data(
                session_id, {"address": mapper.get(selected_option)}
            )
            if session.get("order_type") == "deposit":
                return self._deposit(session)
            elif session.get("order_type") == "refill":
                return self._refill(session)
            return self._upgrade(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_delivery_address")
        return self.ussd_retry(session_id=session_id, prompt="_delivery_address")

    def _deposit(self, session: dict, **kwargs):
        """Serves the menu for deposit"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_delivery_address")
        self.set_handler(session_id=session_id, method="_deposit_option")
        header, options = self.deposit_controller.home()
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=header, options=options, back=True
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _deposit_option(self, session: dict):
        """Handles the input on the deposit menu"""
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
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_deposit")
        return self.ussd_retry(session_id=session_id, prompt="_deposit")

    def _cash_deposit(self, session: dict, **kwargs):
        """Serves the menu for cash deposit"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_deposit")
        self.set_handler(session_id=session_id, method="_cash_deposit_option")
        header, options, data_fields = self.deposit_controller.cash_cylinders(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=header, options=options, back=True
        )
        mapper = self.option_mapper(data=options, data_fields=data_fields)
        self.update_session(session_id, {"cash_cylinder": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cash_deposit_option(self, session: dict):
        """Handles the input on the cash deposit menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("cash_cylinder")
        if selected_option in mapper:
            self.stack_prompt(session_id, prompt="_cash_deposit")
            newgas_cylinder = self.deposit_controller.cash_cylinder_cost_details(
                user_id=session.get("newgas").get("user_id"),
                phone=session.get("newgas").get("phone"),
                newgas_cylinder=mapper.get(selected_option),
            )
            self.newgas_data(session_id, {"newgas_cylinder": newgas_cylinder})
            return self._delivery_type(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_cash_deposit")
        return self.ussd_retry(session_id=session_id, prompt="_cash_deposit")

    def _cylinder_deposit(self, session: dict, **kwargs):
        """Serves the menu for cylinder deposit"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_deposit")
        self.set_handler(session_id=session_id, method="_cylinder_deposit_option")
        header, options, data_fields = self.deposit_controller.exchange_cylinders(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=header, options=options, back=True
        )
        mapper = self.option_mapper(data=options, data_fields=data_fields)
        self.update_session(session_id, {"exchange_cylinder": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cylinder_deposit_option(self, session: dict):
        """Handles the input on the cylinder deposit menu"""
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
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_cylinder_deposit")
        return self.ussd_retry(session_id=session_id, prompt="_cylinder_deposit")

    def _cylinder_exchange(self, session: dict, **kwargs):
        """Serves the menu for NewGas cylinders"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_cylinder_deposit")
        self.set_handler(session_id=session_id, method="_cylinder_exchange_option")
        _, options, data_fields = self.deposit_controller.cash_cylinders(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header="Select your preferred cylinder size",
            options=options,
            back=True,
        )
        mapper = self.option_mapper(data=options, data_fields=data_fields)
        self.update_session(session_id, {"newgas_cylinder": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _cylinder_exchange_option(self, session: dict):
        """Handles the input on the NewGas cylinder menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("newgas_cylinder")
        if selected_option in mapper:
            self.stack_prompt(session_id, prompt="_cylinder_exchange")
            newgas_cylinder = self.deposit_controller.exchange_cylinder_cost_details(
                user_id=session.get("newgas").get("user_id"),
                phone=session.get("newgas").get("phone"),
                newgas_cylinder=mapper.get(selected_option),
                exchange_cylinder=session.get("newgas").get("exchange_cylinder"),
            )
            self.newgas_data(session_id, {"newgas_cylinder": newgas_cylinder})
            return self._delivery_type(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_cylinder_exchange")
        else:
            return self.ussd_retry(session_id=session_id, prompt="_cylinder_exchange")

    def _refill(self, session: dict, **kwargs):
        """Serves the base menu for refill"""
        session_id = session.get("id")
        self.newgas_data(session_id, {"order_type": "refill"})
        self.stack_prompt(session_id=session_id, prompt="_delivery_address")
        (
            customer_deposit,
            deposit_fields,
        ) = self.deposit_controller.deposit_cylinders(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
            address_id=session.get("newgas").get("address").get("id"),
        )
        if customer_deposit:
            if len(customer_deposit) == 1:
                refill_cylinders, data_fields = self.refill_controller.refill(
                    user_id=session.get("newgas").get("user_id"),
                    phone=session.get("newgas").get("phone"),
                    deposits=customer_deposit,
                )
                session = self.newgas_data(
                    session.get("id"), {"exchange_cylinder": customer_deposit[0]}
                )
                if len(refill_cylinders) == 1:
                    menu_text = self._single_refill(session, refill_cylinders[0])
                else:
                    menu_text = self._multiple_refill(
                        session, refill_cylinders, data_fields
                    )
            else:
                menu_text = self._multiple_deposits_refill(
                    session=session,
                    deposits=customer_deposit,
                    deposit_fields=deposit_fields,
                )
        else:
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header="Deposit not found. Kindly make a deposit",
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
        header, options = self.refill_controller.confirm(newgas_cylinder)
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=header, options=options, back=True
        )
        self.newgas_data(session.get("id"), {"newgas_cylinder": newgas_cylinder})
        return menu_text

    def _multiple_refill(
        self, session: dict, refill_cylinders: list, data_fields: list
    ):
        """Serves the menu for multiple refill options"""
        self.set_handler(session_id=session.get("id"), method="_refill_option")
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header="Please select the size to refill",
            options=refill_cylinders,
            back=True,
        )
        mapper = self.option_mapper(data=refill_cylinders, data_fields=data_fields)
        self.update_session(session.get("id"), {"refill_cylinder_mapper": mapper})
        return menu_text

    def _refill_option(self, session: dict):
        """Handles the input on the multiple refill menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("refill_cylinder_mapper")
        if selected_option in mapper:
            self.stack_prompt(session_id, prompt="_refill")
            newgas_cylinder = self.refill_controller.refill_cylinder_cost_details(
                user_id=session.get("newgas").get("user_id"),
                phone=session.get("newgas").get("phone"),
                newgas_cylinder=mapper.get(selected_option),
                exchange_cylinder=session.get("newgas").get("exchange_cylinder"),
            )
            session = self.newgas_data(session_id, {"newgas_cylinder": newgas_cylinder})
            return self._refill_confirmation(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_refill")
        return self.ussd_retry(session_id=session_id, prompt="_refill")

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
        refill_cylinders, data_fields = self.refill_controller.refill(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
            deposits=[refill_deposit],
        )
        if len(refill_cylinders) == 1:
            menu_text = self._single_refill(session, refill_cylinders[0])
        else:
            self.set_handler(session_id=session_id, method="_refill_option")
            menu_text = self._multiple_refill(session, refill_cylinders, data_fields)
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _refill_confirmation(self, session, **kwargs):
        """Serves the menu for confirming refill"""
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_refill_confirmation_option")
        newgas_data = session.get("newgas")
        header, options = self.refill_controller.confirm(
            newgas_cylinder=newgas_data.get("newgas_cylinder")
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
            return self._delivery_type(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_refill_confirmation")

    def _upgrade(self, session: dict, **kwargs):
        """Serves the menu for upgrade"""
        session_id = session.get("id")
        self.newgas_data(session_id, {"order_type": "refill"})
        (
            customer_deposit,
            deposit_fields,
        ) = self.deposit_controller.deposit_cylinders(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
            address_id=session.get("newgas").get("address").get("id"),
        )
        if customer_deposit:
            self.stack_prompt(session_id=session_id, prompt="_delivery_address")
            if len(customer_deposit) == 1:
                deposit = customer_deposit[0]
                upgrade_cylinders, data_fields = self.upgrade_controller.upgrade(
                    user_id=session.get("newgas").get("user_id"),
                    phone=session.get("newgas").get("phone"),
                    deposits=customer_deposit,
                )
                session = self.newgas_data(
                    session.get("id"), {"exchange_cylinder": deposit}
                )
                if len(upgrade_cylinders) == 1:
                    menu_text = self._single_upgrade(session, upgrade_cylinders[0])
                elif len(upgrade_cylinders) > 1:
                    menu_text = self._multiple_upgrade(
                        session, upgrade_cylinders, data_fields
                    )
                else:
                    menu_text = self.dynamic_menu_option(
                        session_id=session_id,
                        header=f"{deposit.get('label')} is the highest level for {deposit.get('material')}. You cannot upgrade further",  # noqa
                        back=True,
                    )
            else:
                menu_text = self._multiple_deposits_upgrade(
                    session,
                    deposits=customer_deposit,
                    deposit_fields=deposit_fields,
                )
        else:
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header="Deposit not found. Kindly make a deposit",
                back=True,
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _multiple_deposits_upgrade(
        self, session: dict, deposits: list, deposit_fields: list
    ):
        """Serves the menu for multiple deposit upgrade"""
        self.set_handler(
            session_id=session.get("id"), method="_upgrade_deposit_cylinders"
        )
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header="Please select which deposit to upgrade",
            options=deposits,
            back=True,
        )
        mapper = self.option_mapper(data=deposits, data_fields=deposit_fields)
        self.update_session(session.get("id"), {"upgrade_deposit_mapper": mapper})
        return menu_text

    def _single_upgrade(self, session: dict, upgrade: dict):
        """Serves the menu for single upgrade option"""
        self.set_handler(
            session_id=session.get("id"), method="_upgrade_confirmation_option"
        )
        exchange_cylinder = session.get("newgas").get("exchange_cylinder")
        newgas_cylinder = self.upgrade_controller.upgrade_cylinder_cost_details(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("phone"),
            newgas_cylinder=upgrade,
            exchange_cylinder=exchange_cylinder,
        )
        header, options = self.upgrade_controller.confirm(
            exchange_cylinder, newgas_cylinder
        )
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"), header=header, options=options
        )
        self.newgas_data(session.get("id"), {"newgas_cylinder": newgas_cylinder})
        return menu_text

    def _multiple_upgrade(
        self, session: dict, upgrade_cylinders: list, data_fields: list
    ):
        """Serves the menu for multiple upgrade options"""
        self.set_handler(session_id=session.get("id"), method="_upgrade_option")
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header="Please select the size to upgrade",
            options=upgrade_cylinders,
            back=True,
        )
        mapper = self.option_mapper(data=upgrade_cylinders, data_fields=data_fields)
        self.update_session(session.get("id"), {"upgrade_cylinder_mapper": mapper})
        return menu_text

    def _upgrade_option(self, session: dict):
        """Handles the input on the multiple upgrade menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("upgrade_cylinder_mapper")
        if selected_option in mapper:
            self.stack_prompt(session_id, prompt="_upgrade")
            newgas_cylinder = self.upgrade_controller.upgrade_cylinder_cost_details(
                user_id=session.get("newgas").get("user_id"),
                phone=session.get("phone"),
                newgas_cylinder=mapper.get(selected_option),
                exchange_cylinder=session.get("newgas").get("exchange_cylinder"),
            )
            session = self.newgas_data(session_id, {"newgas_cylinder": newgas_cylinder})
            return self._upgrade_confirmation(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_upgrade")
        return self.ussd_retry(session_id=session_id, prompt="_upgrade")

    def _upgrade_deposit_cylinders(self, session: dict):
        """Handles the input on the multiple deposit menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("upgrade_deposit_mapper")
        if selected_option in mapper:
            self.stack_prompt(session_id, prompt="_upgrade")
            session = self.newgas_data(
                session_id, {"exchange_cylinder": mapper.get(selected_option)}
            )
            return self._upgrade_deposit(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_upgrade")
        return self.ussd_retry(session_id=session_id, prompt="_upgrade")

    def _upgrade_deposit(self, session, **kwargs):
        """Serves the menu for upgrade"""
        session_id = session.get("id")
        deposit = session.get("newgas").get("exchange_cylinder")
        upgrade_cylinders, data_fields = self.upgrade_controller.upgrade(
            user_id=session.get("newgas").get("user_id"),
            phone=session.get("newgas").get("phone"),
            deposits=[deposit],
        )
        if len(upgrade_cylinders) == 1:
            menu_text = self._single_upgrade(session, upgrade_cylinders[0])
        elif len(upgrade_cylinders) > 1:
            self.set_handler(session_id=session_id, method="_upgrade_option")
            menu_text = self._multiple_upgrade(session, upgrade_cylinders, data_fields)
        else:
            menu_text = self.dynamic_menu_option(
                session_id=session_id,
                header=f"{deposit.get('label')} is the highest level for {deposit.get('material')}. You cannot upgrade further",  # noqa
                back=True,
            )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _upgrade_confirmation(self, session, **kwargs):
        """Serves the menu for confirming upgrade"""
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_upgrade_confirmation_option")
        newgas_data = session.get("newgas")
        header, options = self.upgrade_controller.confirm(
            exchange=newgas_data.get("exchange_cylinder"),
            upgrade=newgas_data.get("newgas_cylinder"),
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id, header=header, options=options, back=True
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _upgrade_confirmation_option(self, session: dict):
        """Handles the input on the upgrade confirmation menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_upgrade_confirmation")
            return self._delivery_type(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_refill_confirmation")

    def _delivery_type(self, session: dict, **kwargs):
        """Serves the menu for delivery type"""
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_delivery_type_option")
        delivery_types, data_fields = self.newgas_service.get_delivery_type(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header="Chose your preferred delivery option",
            options=delivery_types,
            back=True,
        )
        mapper = self.option_mapper(data=delivery_types, data_fields=data_fields)
        self.update_session(session_id, {"delivery_type_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _delivery_type_option(self, session: dict):
        """Handles the input on the delivery type menu"""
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
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="deposit_delivery")
        else:
            return self.ussd_retry(session_id=session_id, prompt="deposit_delivery")

    def _regular_delivery(self, session: dict, **kwargs):
        """Serves the menu for regular delivery"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_delivery_type")
        self.set_handler(session_id=session_id, method="_regular_delivery_option")
        time_slots, data_fields = self.newgas_service.get_regular_delivery_time_slots(
            user_id=session.get("newgas").get("user_id"), phone=session.get("phone")
        )
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header="Your order will be delivered within the next 24 hours. Please select your preferred time slot",  # noqa
            options=time_slots,
            back=True,
        )
        mapper = self.option_mapper(data=time_slots, data_fields=data_fields)
        self.update_session(session_id, {"regular_delivery_mapper": mapper})
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _regular_delivery_option(self, session: dict):
        """Handles the input on the regular delivery menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        mapper = session.get("regular_delivery_mapper")
        if selected_option in mapper:
            self.newgas_data(
                session_id, {"delivery_option": mapper.get(selected_option)}
            )
            self.stack_prompt(session_id, prompt="_regular_delivery")
            return self._order_summary(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_regular_delivery")
        return self.ussd_retry(session_id=session_id, prompt="_regular_delivery")

    def _express_delivery(self, session: dict, **kwargs):
        """Serves the menu for express delivery"""
        session_id = session.get("id")
        self.stack_prompt(session_id=session_id, prompt="_delivery_type")
        self.set_handler(session_id=session_id, method="_express_delivery_option")
        menu_text = self.dynamic_menu_option(
            session_id=session_id,
            header=session.get("express"),
            options=["confirm"],
            back=True,
        )
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _express_delivery_option(self, session: dict):
        """Handles the input on the express delivery menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id, prompt="_express_delivery")
            return self._order_summary(session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        return self.ussd_retry(session_id=session_id, prompt="_express_delivery")

    def _order_summary(self, session, **kwargs):
        """Serves the menu for order summary"""
        session_id = session.get("id")
        self.set_handler(session_id=session_id, method="_order_summary_option")
        newgas_data = session.get("newgas")
        if session.get("order_type") == "deposit":
            menu_text = self._deposit_order_summary(session_id, newgas_data)
        elif session.get("order_type") == "refill":
            menu_text = self._refill_order_summary(session_id, newgas_data)
        else:
            menu_text = self._upgrade_order_summary(session_id, newgas_data)
        return self.ussd_proceed(menu=menu_text, session_id=session_id, **kwargs)

    def _deposit_order_summary(self, session_id: str, newgas_data: dict):
        """Summarizes a deposit order"""
        if newgas_data.get("exchange_cylinder"):
            header, options = self.deposit_controller.exchange_summary(
                newgas_cylinder=newgas_data.get("newgas_cylinder"),
                exchange_cylinder=newgas_data.get("exchange_cylinder"),
                delivery=newgas_data.get("delivery"),
            )
        else:
            header, options = self.deposit_controller.cash_summary(
                newgas_cylinder=newgas_data.get("newgas_cylinder"),
                delivery=newgas_data.get("delivery"),
            )
        return self.dynamic_menu_option(
            session_id=session_id, header=header, options=options, back=True
        )

    def _refill_order_summary(self, session_id: str, newgas_data: dict):
        """Summarizes a refill order"""
        header, options = self.refill_controller.summary(
            newgas_cylinder=newgas_data.get("newgas_cylinder"),
            delivery=newgas_data.get("delivery"),
        )
        return self.dynamic_menu_option(
            session_id=session_id, header=header, options=options, back=True
        )

    def _upgrade_order_summary(self, session_id: str, newgas_data: dict):
        """Summarizes an upgrade order"""
        header, options = self.upgrade_controller.summary(
            newgas_cylinder=newgas_data.get("newgas_cylinder"),
            delivery=newgas_data.get("delivery"),
        )
        return self.dynamic_menu_option(
            session_id=session_id, header=header, options=options, back=True
        )

    def _order_summary_option(self, session: dict):
        """Handles the input on the order summary menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        if selected_option == "1":
            self.stack_prompt(session_id=session_id, prompt="_order_summary")
            return self.payment_gateway(session=session)
        elif selected_option == "0":
            return self.ussd_back(session_id=session_id, session=session)
        elif selected_option == "#":
            return self.ussd_next(session_id=session_id, prompt="_order_summary")
        return self.ussd_retry(session_id=session_id, prompt="_order_summary")
