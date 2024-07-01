from app.models import UserModel
from app.repositories import UserDepositRepository
from app.services import RedisService

from .account_controller import AccountController
from .base_menu_controller import BaseMenuController
from .customer_care_controller import CustomerCareController
from .deposit_controller import DepositController
from .order_controller import OrderController
from .refill_controller import RefillController
from .upgrade_controller import UpgradeController


class RegisteredUserController(BaseMenuController):
    def __init__(
        self,
        redis_service: RedisService,
        deposit_controller: DepositController,
        order_controller: OrderController,
        account_controller: AccountController,
        customer_care_controller: CustomerCareController,
        refill_controller: RefillController,
        upgrade_controller: UpgradeController,
        user_deposit_repository: UserDepositRepository,
    ):
        self.redis_service = redis_service
        self.deposit_controller = deposit_controller
        self.order_controller = order_controller
        self.account_controller = account_controller
        self.customer_care_controller = customer_care_controller
        self.refill_controller = refill_controller
        self.upgrade_controller = upgrade_controller
        self.user_deposit_repository = user_deposit_repository
        super().__init__(redis_service)

    def start(self, telco_ussd_service, user: UserModel):
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(phone=user.phone)
        self.init_flow(session=session, handler=session.get("handler") or "_home")
        return self.execute(phone=user.phone)

    def _home(self, session: dict, **kwargs):
        self.set_handler(method="_home_option", phone=session.get("phone"))
        return self.ussd_proceed(
            menu=self.registered_user_menu(phone=session.get("phone")),
        )

    def _home_option(self, session: dict, **kwargs):
        selected_option = session.get("current_input")
        phone = session.get("phone")
        session["handler"] = None
        if not session.get("base_option"):
            session["base_option"] = selected_option
        self.update_session(phone=phone, obj_in=session)
        return self.menu_option(phone, session.get("base_option") or selected_option)

    def menu_option(self, phone: str, option: str):
        if self.get_user_data(phone=phone).deposit:
            menus = {
                "1": self.refill_controller.start,
                "2": self.order_controller.start,
                "3": self.account_controller.start,
                "4": self.upgrade_controller.start,
                "5": self.customer_care_controller.start,
            }
        else:
            menus = {
                "1": self.deposit_controller.start,
                "2": self.order_controller.start,
                "3": self.account_controller.start,
                "4": self.customer_care_controller.start,
            }
        selected_menu = menus.get(option)
        if not selected_menu:
            return self.ussd_end(
                phone=phone,
                menu={"header": "invalid input"},
            )
        return selected_menu(phone=phone, telco_ussd_service=self.telco_ussd_service)

    def execute(self, phone: str):
        session = self.get_session(phone=phone)
        if session.get("base_option"):
            return self.menu_option(phone, session.get("base_option"))
        return super().execute(phone=phone)
