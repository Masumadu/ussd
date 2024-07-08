import uuid

import sqlalchemy as sa

from app.core.database import Base

from .base_model import BaseModel

# from app.utils import GUID


class UserOrderItemModel(Base, BaseModel):
    __tablename__ = "user_order_items"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    user_id = sa.Column(sa.ForeignKey("users.id"), nullable=False, index=True)
    order_id = sa.Column(sa.ForeignKey("user_orders.id"), nullable=False, index=True)
    name = sa.Column(sa.String)
    material_type = sa.Column(sa.String)
    measuring_unit = sa.Column(sa.String)
    weight = sa.Column(sa.String)
    quantity = sa.Column(sa.Integer)
    deposit_cost = sa.Column(sa.Numeric)
    gas_cost = sa.Column(sa.Numeric)
    newgas_order_item = sa.Column(sa.String)
