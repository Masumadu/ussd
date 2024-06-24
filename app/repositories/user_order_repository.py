from app.core.repository import SQLBaseRepository
from app.models import UserOrderModel


class UserOrderRepository(SQLBaseRepository):
    model = UserOrderModel
