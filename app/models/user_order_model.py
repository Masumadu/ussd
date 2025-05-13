import uuid

import sqlalchemy as sa

from app.core.database import Base

from .base_model import BaseModel


class UserOrderModel(Base, BaseModel):
    __tablename__ = "user_orders"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    user_id = sa.Column(sa.ForeignKey("users.id"), nullable=False, index=True)
    newgas_order = sa.Column(sa.String, index=True)
    is_confirmed = sa.Column(
        sa.Boolean, default=False, nullable=False, server_default="False"
    )
