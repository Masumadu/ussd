from app.core.repository import SQLBaseRepository
from app.models import UserAddressModel


class UserAddressRepository(SQLBaseRepository):
    model = UserAddressModel
    object_name = "address"
