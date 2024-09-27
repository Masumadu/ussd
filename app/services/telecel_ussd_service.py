from app.core.service_interfaces import UssdServiceInterface
from app.schema import TelecelUssdOutboundSchema


class TelecelUssdService(UssdServiceInterface):
    # noinspection PyMethodMayBeStatic
    def send_message(self, ussd_string: str, type_: str):
        """send ussd message to user"""
        return TelecelUssdOutboundSchema(type=type_, msg=ussd_string).to_xml()

    # noinspection PyMethodMayBeStatic
    def proceed(self, menu: str, session: dict):
        """proceeds to the next prompt"""
        return self.send_message(ussd_string=menu, type_=str(2))

    def end(self, menu: str, session: dict):
        """ends the ussd flow"""
        return self.send_message(ussd_string=menu, type_=str(2))
