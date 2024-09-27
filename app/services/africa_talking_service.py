from app.core.service_interfaces import UssdServiceInterface


class AfricaTalkingService(UssdServiceInterface):
    # noinspection PyMethodMayBeStatic
    def proceed(self, menu: str, session: dict):
        """proceeds to the next prompt"""
        return f"CON {menu}"

    def end(self, menu: str, session: dict):
        """ends the ussd flow"""
        return f"END {menu}"
