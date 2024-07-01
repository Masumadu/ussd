from app.core.repository import SQLBaseRepository
from app.models import UserDepositModel


class UserDepositRepository(SQLBaseRepository):
    model = UserDepositModel
    object_name = "deposit"
