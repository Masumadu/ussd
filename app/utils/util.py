import json
import uuid
from xml.etree.ElementTree import ParseError

from fastapi import Request
from fastapi.logger import logger
from pydantic import ValidationError

from app.constants import SESSION_EXPIRATION
from app.core.exceptions import AppException
from app.services import RedisService

from .validator import validate_phone

redis_instance: RedisService = RedisService()


class SessionHandler:
    # noinspection PyMethodMayBeStatic
    def user_session(
        self, request: Request, session_id: str, phone: str, user_input: str, **kwargs
    ):
        session = redis_instance.get(session_id)
        # logger.error(f"users session {session}")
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
        # print("this is the session now ", session)
        return request


class AfricaTalkingSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        form = await request.form()
        logger.error(f"africa-talking users request {form}")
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
            character_limit=135,
        )


class MtnSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        request_data = await request.json()
        logger.error(f"mtn users request {request_data}")
        phone_number = request_data.get("msisdn")
        session_id = request_data.get("sessionId")
        text = request_data.get("ussdString")
        return self.user_session(
            request=request,
            session_id=session_id,
            phone=phone_number,
            user_input=text,
            character_limit=135,
            message_type=request_data.get("messageType"),
        )


class TelecelSessionHandler(SessionHandler):
    async def __call__(self, request: Request):
        try:
            request_data = await request.body()
            query_param = request.query_params
            path_param = request.path_params
            logger.error(f"telecel raw data: {request_data}")
            logger.error(f"telecel query param: {query_param}")
            logger.error(f"telecel path param: {path_param}")
            # request_data = TelecelUssdInboundSchema.from_xml(request_data).model_dump()
            request_data = {
                "msg": "815",
                "msisdn": "233247059697",
                "sessionid": str(uuid.uuid4()),
                "type": "1",
            }
            logger.info(f"telecel cleaned data: {request_data}")
            phone_number = request_data.get("msisdn")
            session_id = request_data.get("sessionid")
            text = request_data.get("msg")
            return self.user_session(
                request=request,
                session_id=session_id,
                phone=phone_number,
                user_input=text,
                character_limit=130,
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
            query_param = request.query_params
            path_param = request.path_params
            logger.error(f"airtel tigo raw data: {request_data}")
            logger.error(f"airteltigo query param: {query_param}")
            logger.error(f"airteltigo path param: {path_param}")
            # request_data = AirtelTigoUssdInboundSchema.from_xml(request_data).model_dump()
            request_data = {
                "userData": "815",
                "msisdn": "233247059697",
                "requestId": str(uuid.uuid4()),
                "type": "1",
                "starCode": "815",
            }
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
                character_limit=150,
            )
        except (ValidationError, ParseError) as exc:
            raise AppException.ValidationException(
                error_message=f"ValidationError({exc})"
            )
