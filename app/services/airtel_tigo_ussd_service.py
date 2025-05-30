from datetime import datetime
from typing import Literal

from app.core.service_interfaces import UssdServiceInterface
from app.schema import (
    AirtelTigoUssdOutboundSchema,
    OutboundDataSet,
    OutboundParam,
)
from config import settings


class AirtelTigoUssdService(UssdServiceInterface):
    # noinspection PyMethodMayBeStatic
    def send_message(self, menu: str, session: dict, response: Literal["1", "2"]):
        """send ussd message to user"""
        return AirtelTigoUssdOutboundSchema(
            requestId=session.get("id"),
            msisdn=session.get("phone"),
            sessionId=session.get("sessionId"),
            starCode=session.get("starCode"),
            langId="1",
            encodingScheme="0",
            dataset=[
                OutboundDataSet(
                    param=OutboundParam(
                        id="1",
                        value=menu,
                        rspFlag=response,
                        rspURL=settings.airtel_tigo_callback_url,
                        default="1",
                        appendIndex="0",
                    )
                )
            ],
            ErrCode="1",
            timeStamp=datetime.now().strftime("%Y/%m/%d %H:%M:%S"),
        ).to_xml()

    # noinspection PyMethodMayBeStatic
    def proceed(self, menu: str, session: dict):
        """proceeds to the next prompt"""
        return self.send_message(session=session, menu=menu, response="1")

    def end(self, menu: str, session: dict):
        """ends the ussd flow"""
        return self.send_message(menu=menu, session=session, response="2")
