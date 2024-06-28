import json

from fastapi import HTTPException, Request

from app.services import RedisService


class AfricaTalkingSessionHandler(RedisService):
    async def __call__(self, request: Request):
        form = await request.form()
        session_id = form.get("sessionId")
        phone_number = form.get("phoneNumber")
        text = form.get("text")
        text_array = text.split("*") if text else [""]
        user_input = text_array[-1]
        if session_id:
            session = self.get(session_id)
            if not session:
                session = {
                    "phone": phone_number,
                    "session_id": session_id,
                    # "previous_inputs": text_array,
                    "current_input": user_input,
                }
            else:
                session = json.loads(session)
                # session["previous_inputs"] = text_array
                session["current_input"] = user_input
            self.set(session_id, json.dumps(session))
            request.state.session_id = session_id
            request.state.phone = phone_number
            return request
        raise HTTPException(detail="request cannot be processed", status_code=500)


class MtnSessionHandler(RedisService):
    async def __call__(self, request: Request):
        request_data = await request.json()
        print("this is the request data ", request_data)
        session_id = request_data.get("sessionId")
        phone_number = request_data.get("msisdn")
        text = request_data.get("ussdString")
        text_array = text.split("*") if text else [""]
        user_input = text_array[-1]
        if session_id:
            session = self.get(session_id)
            if not session:
                session = {
                    "phone": phone_number,
                    "session_id": session_id,
                    "previous_inputs": text_array,
                    "current_input": user_input,
                }
            else:
                session = json.loads(session)
                session["previous_inputs"] = text_array
                session["current_input"] = user_input
            self.set(session_id, json.dumps(session))
            request.state.session_id = session_id
            request.state.phone = phone_number
            return request
        raise HTTPException(detail="request cannot be processed", status_code=500)
