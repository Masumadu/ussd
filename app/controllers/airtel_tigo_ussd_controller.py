from typing import Union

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

    def start(self, phone: str, user: Union[UserModel, None]):
        session = self.get_session(phone=phone)
        if not user:
            return self.unregistered_user(session)
        elif not user.is_kyc_completed:
            return self.registered_pending(session)
        return self.registered_user(user)

    def unregistered_user(self, session: dict):
        """serves the home menu for unregistered users"""
        return self.unregistered_user_controller.start(
            phone=session.get("phone"),
            telco_ussd_service=self.telco_ussd_service,
        )

    def registered_pending(self, session: dict):
        """serves the home menu fore registered but unverified users"""
        self.set_handler(phone=session.get("phone"), method="_review")
        return self.unregistered_user_controller.start(
            phone=session.get("phone"),
            telco_ussd_service=self.telco_ussd_service,
        )

    def registered_user(self, user: UserModel):
        """serves the home menu for registered users"""
        return self.registered_user_controller.start(
            telco_ussd_service=self.telco_ussd_service,
            user=user,
        )
