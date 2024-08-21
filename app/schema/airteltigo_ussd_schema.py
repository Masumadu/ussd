from typing import List

from pydantic_xml import BaseXmlModel, element


class InboundParam(BaseXmlModel):
    id: str = element()
    value: str = element()


class InboundDataSet(BaseXmlModel):
    param: List[InboundParam] = element()


class AirtelTigoUssdInboundSchema(BaseXmlModel, tag="USSDDynMenuRequest"):
    requestId: str = element()
    msisdn: str = element()
    sessionId: str = element()
    starCode: str = element()
    keyWord: str = element()
    featureId: str = element()
    dataSet: InboundDataSet = element()
    userData: str = element()
    timeStamp: str = element()


class OutboundTagSet(BaseXmlModel):
    id: str = element()


class OutboundParam(BaseXmlModel):
    id: str = element()
    value: str = element()


class OutboundDataSet(BaseXmlModel):
    param: OutboundParam = element()


class AirtelTigoUssdOutboundSchema(BaseXmlModel, tag="USSDDynMenuResponse"):
    requestId: str = element()
    msisdn: str = element()
    sessionId: str = element()
    starCode: str = element()
    dataset: List[OutboundParam] = element()
    ErrCode: str = element()
    timeStamp: str = element()
