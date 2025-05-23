import uuid

import sqlalchemy as sa
from sqlalchemy.orm import relationship

from app.core.database import Base

from .base_model import BaseModel


class UserModel(Base, BaseModel):
    __tablename__ = "users"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    phone = sa.Column(sa.String, unique=True, index=True)
    newgas_user_id = sa.Column(sa.String, index=True)
    newgas_lead_id = sa.Column(sa.String, index=True)
    is_kyc_completed = sa.Column(sa.Boolean, default=False)
    is_verified_by_newgas = sa.Column(sa.Boolean, default=False)
    last_active = sa.Column(sa.DateTime(timezone=True))
    orders = relationship(
        "UserOrderModel", backref="user", lazy="selectin", uselist=True
    )

    def __repr__(self):
        return f"UserAccount({self.phone})"
