import telnetlib

from fastapi.logger import logger

from app.core.exceptions import AppException, AppExceptionCase
from app.repositories import UserRepository
from app.services import NewgasService, RedisService
from config import settings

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
    ):
        self.redis_service = redis_service
        self.newgas_service = newgas_service
        self.user_repository = user_repository
        self.mtn_ussd_controller = mtn_ussd_controller
        self.airtel_tigo_ussd_controller = airtel_tigo_ussd_controller
        self.telecel_ussd_controller = telecel_ussd_controller
        self.africa_talking_controller = africa_talking_controller

    async def africa_talking(self, session_id: str, phone: str):
        """Handles ussd calls from africa talking users"""
        try:
            return await self.africa_talking_controller.start(
                session_id=session_id,
                user=await self.newgas_service.verify_account(phone),
            )
        except AppExceptionCase as exc:
            return self.raise_exc(
                exception=exc,
                error_code=exc.error_code,
                controller=self.africa_talking_controller,
                session_id=session_id,
            )
        except Exception as exc:
            return self.raise_exc(
                exception=exc,
                controller=self.africa_talking_controller,
                session_id=session_id,
            )

    async def mtn(self, session_id: str, phone: str, message_type: str):
        """Handles ussd calls from mtn users"""
        try:
            if message_type in ["0", "1"]:
                return await self.mtn_ussd_controller.start(
                    session_id=session_id,
                    user=await self.newgas_service.verify_account(phone),
                )
            return None
        except AppExceptionCase as exc:
            return self.raise_exc(
                exception=exc,
                error_code=exc.error_code,
                controller=self.mtn_ussd_controller,
                session_id=session_id,
            )
        except Exception as exc:
            return self.raise_exc(
                exception=exc,
                controller=self.mtn_ussd_controller,
                session_id=session_id,
            )

    async def telecel(self, session_id: str, phone: str, message_type: str):
        """Handles ussd calls from telecel users"""
        try:
            if message_type in ["1", "2"]:
                return await self.telecel_ussd_controller.start(
                    session_id=session_id,
                    user=await self.newgas_service.verify_account(phone),
                )
            return None
        except AppExceptionCase as exc:
            return self.raise_exc(
                exception=exc,
                error_code=exc.error_code,
                controller=self.telecel_ussd_controller,
                session_id=session_id,
            )
        except Exception as exc:
            return self.raise_exc(
                exception=exc,
                controller=self.telecel_ussd_controller,
                session_id=session_id,
            )

    async def airtel_tigo(self, session_id: str, phone: str):
        """Handles ussd calls from airtel tigo users"""
        try:
            return await self.airtel_tigo_ussd_controller.start(
                session_id=session_id,
                user=await self.newgas_service.verify_account(phone),
            )
        except AppExceptionCase as exc:
            return self.raise_exc(
                exception=exc,
                error_code=exc.error_code,
                controller=self.airtel_tigo_ussd_controller,
                session_id=session_id,
            )
        except Exception as exc:
            return self.raise_exc(
                exception=exc,
                controller=self.airtel_tigo_ussd_controller,
                session_id=session_id,
            )

    # noinspection PyMethodMayBeStatic
    def raise_exc(self, exception, controller, session_id, error_code="SYS500"):
        """Handles any exception raised by the application"""
        logger.critical(f"{exception}")
        return controller.ussd_error(session_id, error_code)

    # noinspection PyMethodMayBeStatic
    def health_check(self) -> dict:
        hosts = [
            (settings.airtel_tigo_ussd_host, settings.airtel_tigo_ussd_port),
            (settings.telecel_ussd_host, settings.telecel_ussd_port),
            (settings.mtn_ussd_base_url, settings.mtn_ussd_port),
        ]
        for host, port in hosts:
            try:
                with telnetlib.Telnet(host, port, 10.0):
                    print(f"TelnetConnectionSuccessful({host}:{port})")
            except Exception as exc:
                raise AppException.InternalServerException(
                    error_message=f"TelnetConnectionError({host}:{port}, {exc})"
                )
        return {"status": "success"}
