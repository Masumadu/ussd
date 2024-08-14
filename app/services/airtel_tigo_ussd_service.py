from app.core.service_interfaces import UssdServiceInterface


class AirtelTigoUssdService(UssdServiceInterface):
    # noinspection PyMethodMayBeStatic
    def send_message(self, ussd_string: str, input_required: bool):
        """send ussd message to user"""
        return {
            "statusCode": "0000",
            "statusMessage": "SUCCESSFUL",
            "data": {
                "inboundResponse": ussd_string,
                "userInputRequired": input_required,
            },
        }

    # noinspection PyMethodMayBeStatic
    def proceed(self, menu: str):
        """proceeds to the next prompt"""
        return self.send_message(ussd_string=menu, input_required=True)

    def end(self, menu: str):
        """ends the ussd flow"""
        return self.send_message(ussd_string=menu, input_required=False)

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
