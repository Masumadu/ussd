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

    # noinspection PyMethodMayBeStatic
    def format_menu(self, menu: dict):
        menu_text = ""
        for key, value in menu.items():
            if key == "header":
                if isinstance(value, list):
                    for index, data in enumerate(value):
                        if index == len(value) - 1:
                            menu_text += f"{data}\n\n"
                        else:
                            menu_text += f"{data}\n"
                else:
                    menu_text += f"{value}\n\n"
            else:
                menu_text += f"{key}. {value}\n"
        return menu_text
