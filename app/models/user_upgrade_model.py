import uuid

import sqlalchemy as sa

from app.core.database import Base

from .base_model import BaseModel

# from app.utils import GUID


class UserUpgradeModel(Base, BaseModel):
    __tablename__ = "user_upgrades"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    user_id = sa.Column(sa.ForeignKey("users.id"), nullable=False, index=True)
    order_id = sa.Column(sa.ForeignKey("user_orders.id"), nullable=False, index=True)
    is_current = sa.Column(sa.Boolean, default=True)
    newgas_upgrade = sa.Column(sa.String)
