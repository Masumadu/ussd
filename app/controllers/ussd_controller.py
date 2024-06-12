from app.services import RedisService

from .africa_talking_controller import AfricaTalkingController
from .base_menu_controller import BaseMenu


class UssdController(BaseMenu):
    def __init__(
        self,
        redis_service: RedisService,
        africa_talking_controller: AfricaTalkingController,
    ):
        self.redis_service = redis_service
        self.africa_talking_controller = africa_talking_controller
        super().__init__(redis_service)

    def africa_talking(self, session_id, phone):
        return self.africa_talking_controller.start(session_id=session_id, phone=phone)
