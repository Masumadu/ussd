from app.core.repository import SQLBaseRepository
from app.models import UserOrderDeliveryModel


class UserOrderDeliveryRepository(SQLBaseRepository):
    model = UserOrderDeliveryModel
    object_name = "delivery"
