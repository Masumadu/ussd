from app.core.repository import SQLBaseRepository
from app.models import SubscriptionModel


class SubscriptionRepository(SQLBaseRepository):
    model = SubscriptionModel
    object_name = "subscription"
