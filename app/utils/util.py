import json

from fastapi import Request

from app.services import RedisService


class AfricaTalkingSessionHandler(RedisService):
    async def __call__(self, request: Request):
        form = await request.form()
        phone_number = form.get("phoneNumber")
        text = form.get("text")
        text_array = text.split("*") if text else [""]
        user_input = text_array[-1]
        session = self.get(phone_number)
        if not session:
            session = {"phone": phone_number, "current_input": user_input}
        else:
            session = json.loads(session)
            session["current_input"] = user_input
        self.set(phone_number, json.dumps(session))
        request.state.phone = phone_number
        return request


class MtnSessionHandler(RedisService):
    async def __call__(self, request: Request):
        request_data = await request.json()
        print("this is the request data ", request_data)
        phone_number = request_data.get("msisdn")
        text = request_data.get("ussdString")
        session = self.get(phone_number)
        if not session:
            session = {"phone": phone_number, "current_input": text}
        else:
            session = json.loads(session)
            session["current_input"] = text
        self.set(phone_number, json.dumps(session))
        request.state.phone = phone_number
        return request
