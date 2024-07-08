import uuid

import sqlalchemy as sa

from app.core.database import Base

from .base_model import BaseModel

# from app.utils import GUID


class UserOrderDeliveryModel(Base, BaseModel):
    __tablename__ = "user_orders_delivery"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    user_id = sa.Column(sa.ForeignKey("users.id"), nullable=False, index=True)
    order_id = sa.Column(sa.ForeignKey("user_orders.id"), nullable=False, index=True)
    type = sa.Column(sa.String)
    time_slot = sa.Column(sa.String)
    newgas_order_delivery = sa.Column(sa.String)
