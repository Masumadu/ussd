from app import constants
from app.core.service_interfaces import UssdServiceInterface
from app.repositories import UserRepository
from app.services import RedisService

from ..base_menu_controller import BaseMenuController


class CustomerCareController(BaseMenuController):
    """Serves the menu for account flow"""

    def __init__(self, user_repository: UserRepository, redis_service: RedisService):
        self.user_repository = user_repository
        self.redis_service = redis_service
        super().__init__(redis_service)

    def start(self, session_id: str, telco_ussd_service: UssdServiceInterface):
        """Serves the appropriate menu for customer care flow"""
        self.telco_ussd_service = telco_ussd_service
        session = self.get_session(session_id=session_id)
        self.init_flow(session=session, handler=session.get("handler"))
        return self.execute(session_id=session_id)

    def _home(self, session: dict):
        """Serves the home menu"""
        menu_text = self.dynamic_menu_option(
            session_id=session.get("id"),
            header=f"Thank you for contacting customer care\nKindly reach us on {constants.CUSTOMER_CARE} (Monday to Friday 8:00 AM to 5:00 PM; Saturday 8:00 AM to 3:00 PM)",  # noqa
        )
        return self.ussd_end(session_id=session.get("id"), menu=menu_text)
