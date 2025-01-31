from datetime import datetime, timezone

from fastapi.logger import logger

from app.core.exceptions import AppException, AppExceptionCase
from app.repositories import UserAddressRepository, UserRepository
from app.services import NewgasService, RedisService

from .africa_talking_controller import AfricaTalkingController
from .airtel_tigo_ussd_controller import AirtelTigoUssdController
from .mtn_ussd_controller import MtnUssdController
from .telecel_ussd_controller import TelecelUssdController


class UssdController:
    """Serves the menu for account flow"""

    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        mtn_ussd_controller: MtnUssdController,
        airtel_tigo_ussd_controller: AirtelTigoUssdController,
        telecel_ussd_controller: TelecelUssdController,
        africa_talking_controller: AfricaTalkingController,
        user_repository: UserRepository,
        user_address_repository: UserAddressRepository,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.user_repository = user_repository
        self.user_address_repository = user_address_repository
        self.mtn_ussd_controller = mtn_ussd_controller
        self.airtel_tigo_ussd_controller = airtel_tigo_ussd_controller
        self.telecel_ussd_controller = telecel_ussd_controller
        self.africa_talking_controller = africa_talking_controller

    def user_account(self, phone: str):
        """Verifies users availability in NewGas"""
        try:
            newgas_user = self.newgas_service.get_customer_data(phone)
            try:
                user = self.user_repository.update(
                    filter_params={"phone": phone},
                    obj_in={
                        "newgas_user_id": newgas_user.get("id"),
                        "name": f"{newgas_user.get('first_name')} {newgas_user.get('last_name')}",  # noqa
                        "is_kyc_completed": newgas_user.get("is_kyc_completed"),
                        "is_verified_by_newgas": newgas_user.get("is_kyc_completed"),
                        "last_active": datetime.now(tz=timezone.utc),
                    },
                )
            except AppException.NotFoundException:
                user = self.user_repository.create(
                    obj_in={
                        "name": f"{newgas_user.get('first_name')} {newgas_user.get('last_name')}",  # noqa
                        "phone": phone,
                        "newgas_user_id": newgas_user.get("id"),
                        "is_kyc_completed": newgas_user.get("is_kyc_completed"),
                        "is_verified_by_newgas": newgas_user.get("is_kyc_completed"),
                        "last_active": datetime.now(tz=timezone.utc),
                    }
                )
            return user
        except AppException.BadRequestException:
            return None

    def africa_talking(self, session_id: str, phone: str):
        """Handles ussd calls from africa talking users"""
        try:
            return self.africa_talking_controller.start(
                session_id=session_id, user=self.user_account(phone)
            )
        except AppExceptionCase as exc:
            return self.raise_exc(exc, self.africa_talking_controller, session_id)

    def mtn(self, session_id: str, phone: str, message_type: str):
        """Handles ussd calls from mtn users"""
        try:
            if message_type in ["0", "1"]:
                return self.mtn_ussd_controller.start(
                    session_id=session_id,
                    user=self.user_account(phone),
                )
            return None
        except AppExceptionCase as exc:
            return self.raise_exc(exc, self.mtn_ussd_controller, session_id)

    def telecel(self, session_id: str, phone: str, message_type: str):
        """Handles ussd calls from telecel users"""
        try:
            if message_type in ["1", "2"]:
                return self.telecel_ussd_controller.start(
                    session_id=session_id, user=self.user_account(phone)
                )
            return None
        except AppExceptionCase as exc:
            return self.raise_exc(exc, self.telecel_ussd_controller, session_id)

    def airtel_tigo(self, session_id: str, phone: str):
        """Handles ussd calls from airtel tigo users"""
        try:
            return self.airtel_tigo_ussd_controller.start(
                session_id=session_id, user=self.user_account(phone)
            )
        except AppExceptionCase as exc:
            return self.raise_exc(exc, self.airtel_tigo_ussd_controller, session_id)

    # noinspection PyMethodMayBeStatic
    def raise_exc(self, exc, controller, session_id):
        """Handles any exception raised by the application"""
        logger.critical(f"{exc}")
        return controller.ussd_error(session_id, exc.error_code)
