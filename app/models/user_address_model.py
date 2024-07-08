import uuid

import sqlalchemy as sa

from app.core.database import Base

from .base_model import BaseModel

# from app.utils import GUID


class UserAddressModel(Base, BaseModel):
    __tablename__ = "user_address"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    user_id = sa.Column(
        sa.ForeignKey("users.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    address_code = sa.Column(sa.String, index=True)
    newgas_gp_address = sa.Column(sa.String, index=True)
    newgas_customer_address = sa.Column(sa.String, index=True)

    def __str__(self):
        return f"UserAddress({self.address_code})"

    def __repr__(self):
        return f"UserAddress({self.address_code})"
