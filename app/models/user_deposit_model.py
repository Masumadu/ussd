import uuid

import sqlalchemy as sa

from app.core.database import Base
from app.utils import GUID

from .base_model import BaseModel


class UserDepositModel(Base, BaseModel):
    __tablename__ = "user_deposits"
    id = sa.Column(GUID, primary_key=True, default=uuid.uuid4)
    user_id = sa.Column(
        sa.ForeignKey("users.id"), unique=True, nullable=False, index=True
    )
    order_id = sa.Column(sa.ForeignKey("user_orders.id"), nullable=False, index=True)
    newgas_deposit = sa.Column(sa.String)
