from pydantic_xml import BaseXmlModel, element


class TelecelUssdInboundSchema(BaseXmlModel, tag="ussd"):
    msisdn: str = element()
    sessionid: str = element()
    type: str = element()
    msg: str = element()


class TelecelUssdOutboundSchema(BaseXmlModel, tag="ussd"):
    type: str = element(default="")
    msg: str = element(default="")
