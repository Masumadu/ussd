from typing import List, Optional

from pydantic_xml import BaseXmlModel, element


class InboundParam(BaseXmlModel):
    id: str = element()
    value: Optional[str] = element(default=None)


class InboundDataSet(BaseXmlModel):
    param: List[InboundParam] = element()


class AirtelTigoUssdInboundSchema(BaseXmlModel, tag="USSDDynMenuRequest"):
    requestId: str = element()
    msisdn: str = element()
    timeStamp: str = element()
    starCode: str = element()
    keyWord: str = element()
    featureId: Optional[str] = element(default=None)
    dataSet: InboundDataSet = element()
    userData: str = element()
    sessionId: str = element()


class OutboundTagSet(BaseXmlModel):
    id: str = element()


class OutboundParam(BaseXmlModel):
    id: str = element()
    value: str = element()
    appendIndex: str = element()
    rspFlag: str = element()
    rspURL: str = element()
    default: str = element()


class OutboundDataSet(BaseXmlModel):
    param: OutboundParam = element()


class AirtelTigoUssdOutboundSchema(BaseXmlModel, tag="USSDDynMenuResponse"):
    requestId: str = element()
    msisdn: str = element()
    sessionId: str = element()
    starCode: str = element()
    langId: str = element()
    dataset: List[OutboundDataSet] = element()
    encodingScheme: str = element()
    ErrCode: str = element()
    timeStamp: str = element()
