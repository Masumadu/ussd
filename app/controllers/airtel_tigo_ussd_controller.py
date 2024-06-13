from app.models import UserModel
from app.services import AirtelTigoUssdService, RedisService

from .base_menu_controller import BaseMenuController
from .registered_user_controller import RegisteredUserController
from .unregistered_user_controller import UnregisteredUserController


class AirtelTigoUssdController(BaseMenuController):
    def __init__(
        self,
        redis_service: RedisService,
        unregistered_user_controller: UnregisteredUserController,
        registered_user_controller: RegisteredUserController,
        airtel_tigo_ussd_service: AirtelTigoUssdService,
    ):
        self.redis_service = redis_service
        self.unregistered_user_controller = unregistered_user_controller
        self.registered_user_controller = registered_user_controller
        self.airtel_tigo_ussd_service = airtel_tigo_ussd_service
        super().__init__(
            redis_service=redis_service, telco_ussd_service=airtel_tigo_ussd_service
        )

    def start(self, session_id, phone):
        user = UserModel.query_by_phone(phone=phone)
        session = self.get_session(session_id=session_id)
        if not user:
            return self.unregistered_user(session)
        elif user and not user.is_verified:
            return self.registered_pending(session)
        return self.registered_user(session, user)

    def unregistered_user(self, session: dict):
        """serves the home menu"""
        return self.unregistered_user_controller.start(
            session_id=session.get("session_id"),
            telco_ussd_service=self.telco_ussd_service,
        )

    def registered_pending(self, session: dict):
        """serves the home menu"""
        self.set_handler(session_id=session.get("session_id"), method="_review")
        return self.unregistered_user_controller.start(
            session_id=session.get("session_id"),
            telco_ussd_service=self.telco_ussd_service,
        )

    def registered_user(self, session: dict, user: UserModel):
        """serves the home menu"""
        return self.registered_user_controller.start(
            session_id=session.get("session_id"),
            telco_ussd_service=self.telco_ussd_service,
            user=user,
        )
