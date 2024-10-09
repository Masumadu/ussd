from app.core.service_interfaces import UssdServiceInterface
from app.repositories import UserRepository
from app.services import RedisService

from .base_menu_controller import BaseMenuController


class CustomerCareController(BaseMenuController):
    """Serves account callbacks"""

    def __init__(self, user_repository: UserRepository, redis_service: RedisService):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the menu for customer care"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def _home(self, session: dict):
        """Serves the home menu"""
        menu_text = {
            "header": [
                "Thank you for contacting customer care\n",
                "Kindly reach us on any of the numbers",
                "0200000000/0500000000",
            ]
        }
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
