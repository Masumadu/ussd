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

    # # noinspection PyMethodMayBeStatic
    # def send_message(self, ussd_string: str, input_required: bool):
    #     """send ussd message to user"""
    #     return {
    #         "statusCode": "0000",
    #         "statusMessage": "SUCCESSFUL",
    #         "data": {
    #             "inboundResponse": ussd_string,
    #             "userInputRequired": input_required,
    #         },
    #     }
    #
    # # noinspection PyMethodMayBeStatic
    # def proceed(self, menu: str):
    #     """proceeds to the next prompt"""
    #     return self.send_message(ussd_string=menu, input_required=True)
    #
    # def end(self, menu: str):
    #     """ends the ussd flow"""
    #     return self.send_message(ussd_string=menu, input_required=False)
    #
    # # noinspection PyMethodMayBeStatic
    # def format_menu(self, menu: dict):
    #     menu_text = ""
    #     for key, value in menu.items():
    #         if key == "header":
    #             if isinstance(value, list):
    #                 for index, data in enumerate(value):
    #                     if index == len(value) - 1:
    #                         menu_text += f"{data}\n\n"
    #                     else:
    #                         menu_text += f"{data}\n"
    #             else:
    #                 menu_text += f"{value}\n\n"
    #         else:
    #             menu_text += f"{key}. {value}\n"
    #     return menu_text
