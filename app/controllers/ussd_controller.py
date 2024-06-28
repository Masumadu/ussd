from app.core.exceptions import AppExceptionCase
from app.services import RedisService

from .africa_talking_controller import AfricaTalkingController
from .airtel_tigo_ussd_controller import AirtelTigoUssdController
from .mtn_ussd_controller import MtnUssdController
from .telecel_ussd_controller import TelecelUssdController


class UssdController:
    def __init__(
        self,
        redis_service: RedisService,
        mtn_ussd_controller: MtnUssdController,
        airtel_tigo_ussd_controller: AirtelTigoUssdController,
        telecel_ussd_controller: TelecelUssdController,
        africa_talking_controller: AfricaTalkingController,
    ):
        self.redis_service = redis_service
        self.mtn_ussd_controller = mtn_ussd_controller
        self.airtel_tigo_ussd_controller = airtel_tigo_ussd_controller
        self.telecel_ussd_controller = telecel_ussd_controller
        self.africa_talking_controller = africa_talking_controller

    def africa_talking(self, session_id, phone):
        try:
            return self.africa_talking_controller.start(
                session_id=session_id, phone=phone
            )
        except AppExceptionCase:
            return self.africa_talking_controller.ussd_error(session_id)

    def mtn(self, session_id: str, phone: str):
        try:
            return self.mtn_ussd_controller.start(session_id=session_id, phone=phone)
        except AppExceptionCase:
            return self.mtn_ussd_controller.ussd_error(session_id)

    def telecel(self, session_id: str, phone: str):
        try:
            return self.telecel_ussd_controller.start(
                session_id=session_id, phone=phone
            )
        except AppExceptionCase:
            return self.telecel_ussd_controller.ussd_error(session_id)

    def airtel_tigo(self, session_id: str, phone: str):
        try:
            return self.airtel_tigo_ussd_controller.start(
                session_id=session_id, phone=phone
            )
        except AppExceptionCase:
            return self.airtel_tigo_ussd_controller.ussd_error(session_id)
