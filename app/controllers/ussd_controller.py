from app.services import RedisService

from .africa_talking_controller import AfricaTalkingController


class UssdController:
    def __init__(
        self,
        redis_service: RedisService,
        africa_talking_controller: AfricaTalkingController,
    ):
        self.redis_service = redis_service
        self.africa_talking_controller = africa_talking_controller

    def africa_talking(self, session_id, phone):
        return self.africa_talking_controller.start(session_id=session_id, phone=phone)
