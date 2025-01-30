from app.core.service_interfaces import UssdServiceInterface
from app.models import UserModel
from app.services import NewgasService, RedisService

from .account_controller import AccountController
from .base_menu_controller import BaseMenuController
from .customer_care_controller import CustomerCareController
from .deposit_controller import DepositController
from .order_controller import OrderController
from .purchase_controller import PurchaseController
from .refill_controller import RefillController
from .upgrade_controller import UpgradeController


class RegisteredUserController(BaseMenuController):
    """Serves the menu for registered users flow"""

    def __init__(
        self,
        redis_service: RedisService,
        deposit_controller: DepositController,
        order_controller: OrderController,
        account_controller: AccountController,
        customer_care_controller: CustomerCareController,
        refill_controller: RefillController,
        upgrade_controller: UpgradeController,
        newgas_service: NewgasService,
        purchase_controller: PurchaseController,
    ):
        self.redis_service = redis_service
        self.deposit_controller = deposit_controller
        self.order_controller = order_controller
        self.account_controller = account_controller
        self.customer_care_controller = customer_care_controller
        self.refill_controller = refill_controller
        self.upgrade_controller = upgrade_controller
        self.newgas_service = newgas_service
        self.purchase_controller = purchase_controller
        super().__init__(redis_service)

    def start(
        self, session_id: str, telco_ussd_service: UssdServiceInterface, user: UserModel
    ):
        """Serves the appropriate menu"""
        session = self.update_session(
            session_id=session_id, obj_in={"user_id": str(user.id)}
        )
        self.telco_ussd_service = telco_ussd_service
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id, {"user_id": str(user.newgas_user_id), "phone": user.phone}
        )
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        """Serves the home menu"""
        self.set_handler(method="_home_option", session_id=session.get("id"))
        data = self.registered_user_menu()
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=data.get("header"),
            options=data.get("options"),
        )
        return self.ussd_proceed(menu=menu_text, session_id=session.get("id"), **kwargs)

    def _home_option(self, session: dict, **kwargs):
        """Handles the input on the home menu"""
        selected_option = session.get("current_input")
        session_id = session.get("id")
        session["handler"] = None
        if not session.get("base_option"):
            session["base_option"] = selected_option
        self.update_session(session_id=session_id, obj_in=session)
        return self.menu_option(
            session_id=session_id, option=session.get("base_option") or selected_option
        )

    def menu_option(self, session_id: str, option: str):
        """Serves the base menu for registered users"""
        menus = {
            "1": self.purchase_controller.start,
            "2": self.order_controller.start,
            "3": self.customer_care_controller.start,
        }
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
            return self.menu_option(
                session_id=session_id, option=session.get("base_option")
            )
        return super().execute(session_id=session_id)
