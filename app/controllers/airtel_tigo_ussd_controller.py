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

    def start(self, session_id: str, user: Union[UserModel, None]):
        if not user:
            return self.unregistered_user(session_id=session_id)
        elif not user.is_kyc_completed:
            return self.registered_pending(session_id=session_id)
        return self.registered_user(session_id=session_id, user=user)

    def unregistered_user(self, session_id: str):
        """serves the home menu for unregistered users"""
        return self.unregistered_user_controller.start(
            session_id=session_id,
            telco_ussd_service=self.telco_ussd_service,
        )

    def registered_pending(self, session_id: str):
        """serves the home menu fore registered but unverified users"""
        self.set_handler(session_id=session_id, method="_review")
        return self.unregistered_user_controller.start(
            session_id=session_id,
            telco_ussd_service=self.telco_ussd_service,
        )

    def registered_user(self, session_id: str, user: UserModel):
        """serves the home menu for registered users"""
        return self.registered_user_controller.start(
            session_id=session_id,
            telco_ussd_service=self.telco_ussd_service,
            user=user,
        )
