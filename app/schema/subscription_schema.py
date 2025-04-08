import uuid
from datetime import datetime
from typing import Union

from pydantic import BaseModel

from app.constants import UssdProviderEnum


class SubscriptionSchema(BaseModel):
    id: uuid.UUID
    provider_name: str
    provider_app_id: str
    provider_subscription_id: str
    callback_url: str
    system_name: str
    service_code: str
    status: str
    comment: str
    created_at: datetime
    created_by: Union[str, None]
    updated_at: datetime
    updated_by: Union[str, None]
    is_deleted: bool
    deleted_at: Union[datetime, None]
    deleted_by: Union[str, None]

    class Config:
        from_attributes = True


class AddSubscriptionSchema(BaseModel):
    provider_name: UssdProviderEnum
    provider_app_id: str
    callback_url: str
    system_name: str
    service_code: str

    class Config:
        use_enum_values = True


class UpdateSubscriptionSchema(BaseModel):
    callback_url: str = None
    service_code: str = None
