import json
import re
from xml.etree.ElementTree import ParseError

from fastapi import Request
from fastapi.logger import logger
from pydantic import ValidationError

from app.core.exceptions import AppException
from app.enums import RegularExpressionEnum
from app.schema import (
    AirtelTigoUssdInboundSchema,
    TelecelUssdInboundSchema,
)
from app.services import RedisService


class SessionHandler(RedisService):
    def user_session(
        self, request: Request, session_id: str, phone: str, user_input: str, **kwargs
    ):
        session = self.get(session_id)
        logger.info(f"users session {session}")
        local, international = validate_phone(phone)
        print("this is the number ", local, international)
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
        self.set(session_id, json.dumps(session))
        request.state.session_id = session_id
        request.state.phone = phone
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
        )


class MtnSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        request_data = await request.json()
        logger.info(f"mtn users request {request_data}")
        phone_number = request_data.get("msisdn")
        session_id = request_data.get("sessionId")
        text = request_data.get("ussdString")
        return self.user_session(
            request=request, session_id=session_id, phone=phone_number, user_input=text
        )


class TelecelSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        try:
            request_data = await request.body()
            logger.info(f"telecel raw data: {request_data}")
            request_data = TelecelUssdInboundSchema.from_xml(request_data).dict()
            logger.info(f"telecel cleaned data: {request_data}")
            phone_number = request_data.get("msisdn")
            session_id = request_data.get("sessionid")
            text = request_data.get("msg")
            return self.user_session(
                request=request,
                session_id=session_id,
                phone=phone_number,
                user_input=text,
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
            request_data = AirtelTigoUssdInboundSchema.from_xml(request_data).dict()
            logger.info(f"airtel tigo cleaned data: {request_data}")
            phone_number = request_data.get("msisdn")
            session_id = request_data.get("requestId")
            text = request_data.get("userData")
            return self.user_session(
                request=request,
                session_id=session_id,
                phone=phone_number,
                user_input=text,
                sessionId=request_data.get("sessionId"),
                starCode=request_data.get("starCode"),
            )
        except (ValidationError, ParseError) as exc:
            raise AppException.ValidationException(
                error_message=f"ValidationError({exc})"
            )


def validate_phone(phone_number: str):
    # reminder: split regex into local and international format
    split_regex = RegularExpressionEnum.phone_number.value.split("|")
    # reminder: check if phone number is in local format
    local_format = re.fullmatch("|".join(split_regex[:2]), phone_number)
    # reminder: check if phone number is in international format
    international_format = re.fullmatch("|".join(split_regex[2:]), phone_number)
    if not local_format and not international_format:
        raise AppException.ValidationException("invalid phone number format")
    international = re.sub(r"(^0)|(^233)", "+233", phone_number)
    local = re.sub(r"^\+?233", "0", phone_number)
    return local, international
