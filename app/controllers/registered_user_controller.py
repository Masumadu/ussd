from app.core.service_interfaces import UssdServiceInterface
from app.models import UserModel
from app.repositories import UserDepositRepository
from app.services import NewgasService, RedisService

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
        newgas_service: NewgasService,
    ):
        self.redis_service = redis_service
        self.deposit_controller = deposit_controller
        self.order_controller = order_controller
        self.account_controller = account_controller
        self.customer_care_controller = customer_care_controller
        self.refill_controller = refill_controller
        self.upgrade_controller = upgrade_controller
        self.user_deposit_repository = user_deposit_repository
        self.newgas_service = newgas_service
        super().__init__(redis_service)

    def start(
        self, session_id: str, telco_ussd_service: UssdServiceInterface, user: UserModel
    ):
        self.update_session(session_id=session_id, obj_in={"user_id": str(user.id)})
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        self.newgas_data(
            session_id, {"user_id": str(user.newgas_user_id), "phone": user.phone}
        )
        return self.execute(session_id=session_id)

    def _home(self, session: dict, **kwargs):
        self.set_handler(method="_home_option", session_id=session.get("id"))
        return self.ussd_proceed(
            menu=self.registered_user_menu(session_id=session.get("id")),
            session_id=session.get("id"),
            **kwargs
        )

    def _home_option(self, session: dict, **kwargs):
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
        if self.get_user_data(session_id=session_id).deposit:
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
            self.update_session(session_id=session_id, obj_in={"base_option": None})
            return self.ussd_retry(session_id=session_id, prompt="_home")
        return selected_menu(
            session_id=session_id, telco_ussd_service=self.telco_ussd_service
        )

    def execute(self, session_id: str, **kwargs):
        session = self.get_session(session_id=session_id)
        if session.get("base_option"):
            return self.menu_option(
                session_id=session_id, option=session.get("base_option")
            )
        return super().execute(session_id=session_id)
