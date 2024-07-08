import uuid

import sqlalchemy as sa

from app.core.database import Base

from .base_model import BaseModel

# from app.utils import GUID


class UserOrderPaymentModel(Base, BaseModel):
    __tablename__ = "user_order_payments"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    user_id = sa.Column(sa.ForeignKey("users.id"), nullable=False, index=True)
    order_id = sa.Column(sa.ForeignKey("user_orders.id"), nullable=False, index=True)
    type = sa.Column(sa.String)
    option = sa.Column(sa.String)
    medium = sa.Column(sa.String)
    payable_amount = sa.Column(sa.Numeric)
    payed_amount = sa.Column(sa.Numeric)
    remcash_transaction = sa.Column(sa.String)
