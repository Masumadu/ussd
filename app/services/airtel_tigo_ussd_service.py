from datetime import datetime

from app.core.service_interfaces import UssdServiceInterface
from app.schema import AirtelTigoUssdOutboundSchema, OutboundParam


class AirtelTigoUssdService(UssdServiceInterface):
    # noinspection PyMethodMayBeStatic
    def send_message(self, menu: str, session: dict):
        """send ussd message to user"""
        return AirtelTigoUssdOutboundSchema(
            requestId=session.get("id"),
            msisdn=session.get("phone"),
            sessionId=session.get("sessionId"),
            starCode=session.get("starCode"),
            dataset=[OutboundParam(id="1", value=menu)],
            ErrCode="1",
            timeStamp=datetime.now().strftime("%Y/%m/%d %H:%M:%S"),
        ).to_xml()

    # noinspection PyMethodMayBeStatic
    def proceed(self, menu: str, session: dict):
        """proceeds to the next prompt"""
        return self.send_message(session=session, menu=menu)

    def end(self, menu: str, session: dict):
        """ends the ussd flow"""
        return self.send_message(menu=menu, session=session)
