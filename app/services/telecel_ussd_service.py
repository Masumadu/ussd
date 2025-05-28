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
        return self.send_message(ussd_string=self.escape_characters(menu), type_="2")

    def end(self, menu: str, session: dict):
        """ends the ussd flow"""
        return self.send_message(ussd_string=self.escape_characters(menu), type_="3")

    # noinspection PyMethodMayBeStatic
    def escape_characters(self, string: str):
        escape_map = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&apos;",
            "\n": "&#10;",
        }
        result = []
        for char in string:
            if char in escape_map:
                result.append(escape_map[char])
            else:
                code = ord(char)
                if code < 32:
                    result.append(" ")
                elif code > 127:
                    result.append(f"&#x{code:x};")
                else:
                    result.append(char)
        return "".join(result)
