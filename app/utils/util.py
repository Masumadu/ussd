import cProfile
import json
import pstats
import time
from xml.etree.ElementTree import ParseError

from fastapi import Request
from loguru import logger
from pydantic import ValidationError
from starlette.middleware.base import BaseHTTPMiddleware

from app.constants import (
    AIRTELTIGO_CHARACTER_LIMIT,
    MTN_CHARACTER_LIMIT,
    SESSION_EXPIRATION,
    TELECEL_CHARACTER_LIMIT,
)
from app.core.exceptions import AppException
from app.schema import (
    AirtelTigoUssdInboundSchema,
    TelecelUssdInboundSchema,
)
from app.services import RedisService

from .validator import validate_phone

redis_instance: RedisService = RedisService()


class SessionHandler:
    # noinspection PyMethodMayBeStatic
    def user_session(
        self, request: Request, session_id: str, phone: str, user_input: str, **kwargs
    ):
        session = redis_instance.get(session_id)
        local, international = validate_phone(phone)
        if not session:
            session = {
                "id": session_id,
                "phone_local": local,
                "phone": international,
                "current_input": user_input,
                **kwargs,
            }
        else:
            session = json.loads(session)
            session["current_input"] = user_input
            session["message_type"] = kwargs.get("message_type")
        redis_instance.set(session_id, json.dumps(session), SESSION_EXPIRATION)
        request.state.session_id = session_id
        request.state.phone = session.get("phone")
        request.state.message_type = session.get("message_type")
        return request


class AfricaTalkingSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        form = await request.form()
        logger.info(f"africa-talking users request {form}")
        session_id = form.get("sessionId")
        phone_number = form.get("phoneNumber")
        text = form.get("text")
        text_array = text.split("*") if text else [""]
        user_input = text_array[-1]
        return self.user_session(
            request=request,
            session_id=session_id,
            phone=phone_number,
            user_input=user_input,
            character_limit=MTN_CHARACTER_LIMIT,
        )


class MtnSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        request_data = await request.json()
        logger.info(f"mtn users request {request_data}")
        phone_number = request_data.get("msisdn")
        session_id = request_data.get("sessionId")
        text = request_data.get("ussdString")
        return self.user_session(
            request=request,
            session_id=session_id,
            phone=phone_number,
            user_input=text,
            character_limit=MTN_CHARACTER_LIMIT,
            message_type=request_data.get("messageType"),
        )


class TelecelSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        try:
            request_data = await request.body()
            logger.info(f"telecel raw data: {request_data}")
            request_data = TelecelUssdInboundSchema.from_xml(request_data).model_dump()
            logger.info(f"telecel cleaned data: {request_data}")
            phone_number = request_data.get("msisdn")
            session_id = request_data.get("sessionid")
            text = request_data.get("msg")
            return self.user_session(
                request=request,
                session_id=session_id,
                phone=phone_number,
                user_input=text,
                character_limit=TELECEL_CHARACTER_LIMIT,
                message_type=request_data.get("type"),
            )
        except (ValidationError, ParseError) as exc:
            raise AppException.ValidationException(
                error_message=f"ValidationError({exc})"
            )


class AirtelTigoSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        try:
            request_data = await request.body()
            logger.info(f"airtel tigo raw data: {request_data}")
            request_data = AirtelTigoUssdInboundSchema.from_xml(
                request_data
            ).model_dump()
            logger.info(f"airtel tigo cleaned data: {request_data}")
            phone_number = request_data.get("msisdn")
            session_id = request_data.get("sessionId")
            text = request_data.get("userData")
            return self.user_session(
                request=request,
                session_id=session_id,
                phone=phone_number,
                user_input=text,
                sessionId=request_data.get("sessionId"),
                starCode=request_data.get("starCode"),
                character_limit=AIRTELTIGO_CHARACTER_LIMIT,
            )
        except (ValidationError, ParseError) as exc:
            raise AppException.ValidationException(
                error_message=f"ValidationError({exc})"
            )


class ProcessTimeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start
        logger.info(f"RequestProcessTime({duration:.4f} seconds)")
        return response


def profiler(report_name="profiler_report.prof", limit=10):
    def report(func):
        async def wrapper(self, *args, **kwargs):
            with cProfile.Profile() as profile:
                result = await func(self, *args, **kwargs)
            # reminder: save profiling results to a file
            profile.dump_stats(report_name)
            # reminder: print profiling statistics to console
            stats = pstats.Stats(report_name)
            stats.strip_dirs()
            stats.sort_stats("cumulative")
            stats.print_stats(limit)
            return result

        return wrapper

    return report
