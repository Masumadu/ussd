import json

from fastapi import Request

from app.services import RedisService


class SessionHandler(RedisService):
    def user_session(
        self, request: Request, session_id: str, phone: str, user_input: str
    ):
        session = self.get(session_id)
        if not session:
            session = {"id": session_id, "phone": phone, "current_input": user_input}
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
        print("this is the request data ", request_data)
        phone_number = request_data.get("msisdn")
        session_id = request_data.get("sessionId")
        text = request_data.get("ussdString")
        return self.user_session(
            request=request, session_id=session_id, phone=phone_number, user_input=text
        )
