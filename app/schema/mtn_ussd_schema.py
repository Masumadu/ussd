from typing import Union

from pydantic import BaseModel


class MtnUssdInboundSchema(BaseModel):
    subscriptionId: Union[str, None]
    msisdn: str
    sessionId: str
    messageType: str
    imsi: Union[str, None]
    ussdString: Union[str, None]
    cellId: Union[str, None]
    language: Union[str, None]
    serviceCode: Union[str, None]
    externalSessionId: Union[str, None]

    # class Config:
    #     extra = "allow"
