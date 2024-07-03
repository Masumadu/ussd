from app.core.exceptions import AppException, AppExceptionCase
from app.models import UserModel
from app.repositories import UserRepository
from app.services import NewgasService, RedisService

from .africa_talking_controller import AfricaTalkingController
from .airtel_tigo_ussd_controller import AirtelTigoUssdController
from .mtn_ussd_controller import MtnUssdController
from .telecel_ussd_controller import TelecelUssdController


class UssdController:
    def __init__(
        self,
        redis_service: RedisService,
        newgas_service: NewgasService,
        mtn_ussd_controller: MtnUssdController,
        airtel_tigo_ussd_controller: AirtelTigoUssdController,
        telecel_ussd_controller: TelecelUssdController,
        africa_talking_controller: AfricaTalkingController,
        user_repository: UserRepository,
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.user_repository = user_repository
        self.mtn_ussd_controller = mtn_ussd_controller
        self.airtel_tigo_ussd_controller = airtel_tigo_ussd_controller
        self.telecel_ussd_controller = telecel_ussd_controller
        self.africa_talking_controller = africa_talking_controller

    def user_account(self, phone: str):
        try:
            user: UserModel = self.user_repository.find({"phone": phone})
            if not user.newgas_user:
                self.user_repository.delete_by_id(user.id)
                return None
            if not user.is_kyc_completed:
                newgas_user: dict = self.newgas_service.verify_user(
                    obj_data={
                        "user_id": str(user.id),
                        "phone": user.phone,
                        "pin": user.pin,
                        "newgas_user_id": user.newgas_user,
                    }
                )
                return self.user_repository.update_by_id(
                    obj_id=user.id,
                    obj_in={
                        "is_kyc_completed": newgas_user.get("is_kyc_completed"),
                        "is_verified_by_newgas": newgas_user.get("is_kyc_completed"),
                    },
                )
            return user
        except AppException.NotFoundException:
            return None

    def africa_talking(self, session_id: str, phone: str):
        try:
            return self.africa_talking_controller.start(
                session_id=session_id, user=self.user_account(phone)
            )
        except AppExceptionCase:
            return self.africa_talking_controller.ussd_error(session_id)

    def mtn(self, session_id: str, phone: str):
        try:
            return self.mtn_ussd_controller.start(
                session_id=session_id, user=self.user_account(phone)
            )
        except AppExceptionCase:
            return self.mtn_ussd_controller.ussd_error(session_id)

    def telecel(self, session_id: str, phone: str):
        try:
            return self.telecel_ussd_controller.start(
                session_id=session_id, user=self.user_account(phone)
            )
        except AppExceptionCase:
            return self.telecel_ussd_controller.ussd_error(session_id)

    def airtel_tigo(self, session_id: str, phone: str):
        try:
            return self.airtel_tigo_ussd_controller.start(
                session_id=session_id, user=self.user_account(phone)
            )
        except AppExceptionCase:
            return self.airtel_tigo_ussd_controller.ussd_error(session_id)
