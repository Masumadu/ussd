from fastapi import Response

from app.services import RedisService


class MenuSerializerController:
    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service

    # noinspection PyMethodMayBeStatic
    def africa_talking_ussd_proceed(self, menu_text):
        """proceeds to the next prompt"""
        menu_text = f"CON {menu_text}"
        response = Response(menu_text, 200)
        response.headers["Content-Type"] = "text/plain"
        return response

    def africa_talking_ussd_end(self, menu_text, session_id):
        """ends the ussd flow"""
        self.redis_service.delete(session_id)
        menu_text = f"END {menu_text}"
        response = Response(menu_text, 200)
        response.headers["Content-Type"] = "text/plain"
        return response

    # noinspection PyMethodMayBeStatic
    def africa_talking_menu_text(self, menu: dict):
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
