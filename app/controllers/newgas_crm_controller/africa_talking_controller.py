from typing import Union

from app.models import UserModel
from app.services import AfricaTalkingService, RedisService

from ..base_menu_controller import BaseMenuController
from .registered_user_controller import RegisteredUserController
from .unregistered_user_controller import UnregisteredUserController


class AfricaTalkingController(BaseMenuController):
    """Handles ussd callbacks from user"""

    def __init__(
        self,
        redis_service: RedisService,
        africa_talking_service: AfricaTalkingService,
        unregistered_user_controller: UnregisteredUserController,
        registered_user_controller: RegisteredUserController,
    ):
        self.redis_service = redis_service
        self.unregistered_user_controller = unregistered_user_controller
        self.africa_talking_service = africa_talking_service
        self.registered_user_controller = registered_user_controller
        super().__init__(
            redis_service=redis_service, telco_ussd_service=africa_talking_service
        )

    async def start(self, session_id: str, user: Union[UserModel, None]):
        """Serves the appropriate menu for the ussd flow"""
        if not user:
            return await self.unregistered_user(session_id=session_id)
        elif not user.is_verified_by_newgas:
            return await self.unverified_user(session_id=session_id)
        return await self.registered_user(session_id=session_id, user=user)

    async def unregistered_user(self, session_id: str):
        """serves the menu for unregistered users"""
        return await self.unregistered_user_controller.start(
            session_id=session_id, telco_ussd_service=self.telco_ussd_service
        )

    async def unverified_user(self, session_id: str):
        """serves the menu for registered but unverified users"""
        self.set_handler(session_id=session_id, method="_review")
        return await self.unregistered_user_controller.start(
            session_id=session_id, telco_ussd_service=self.telco_ussd_service
        )

    async def registered_user(self, session_id: str, user: UserModel):
        """serves the menu for registered users"""
        return await self.registered_user_controller.start(
            session_id=session_id, telco_ussd_service=self.telco_ussd_service, user=user
        )
