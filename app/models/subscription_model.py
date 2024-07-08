import uuid

import sqlalchemy as sa

from app.core.database import Base

from .base_model import BaseModel

# from app.utils import GUID


class SubscriptionModel(Base, BaseModel):
    __tablename__ = "subscriptions"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    provider_name = sa.Column(sa.String, nullable=False)
    provider_app_id = sa.Column(sa.String, nullable=False, index=True)
    provider_subscription_id = sa.Column(
        sa.String, unique=True, nullable=False, index=True
    )
    callback_url = sa.Column(sa.String, nullable=False)
    system_name = sa.Column(sa.String)
    service_code = sa.Column(sa.String, nullable=False)
    status = sa.Column(sa.String)
    comment = sa.Column(sa.String)

    __table_args__ = (
        sa.Index(
            "provider_service_code_idx", "provider_app_id", "service_code", unique=True
        ),
    )

    def __repr__(self):
        return f"Subscription({self.provider_name})"
