from app.core.repository import SQLBaseRepository
from app.models import UserOrderItemModel


class UserOrderItemRepository(SQLBaseRepository):
    model = UserOrderItemModel
    object_name = "order item"
