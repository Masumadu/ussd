from app.core.repository import SQLBaseRepository
from app.models import UserUpgradeModel


class UserUpgradeRepository(SQLBaseRepository):
    model = UserUpgradeModel
    object_name = "upgrade"
