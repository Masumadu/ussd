from app.repositories import SubscriptionRepository
from app.services import MtnUssdService


class SubscriptionController:
    def __init__(
        self,
        subscription_repository: SubscriptionRepository,
        mtn_ussd_service: MtnUssdService,
    ):
        self.subscription_repository = subscription_repository
        self.mtn_ussd_service = mtn_ussd_service

    def get_subscriptions(self):
        return self.subscription_repository.index()

    def subscribe(self, obj_data: dict):
        response = self.mtn_ussd_service.subscribe(
            obj_data={
                "service_code": obj_data.get("service_code"),
                "callback_url": obj_data.get("callback_url"),
                "system_name": obj_data.get("system_name"),
                "app_key": obj_data.get("provider_app_id"),
            }
        )
        return self.subscription_repository.create(
            obj_in={
                "provider_name": obj_data.get("provider_name"),
                "provider_app_id": obj_data.get("provider_app_id"),
                "provider_subscription_id": response.get("data").get("id"),
                "callback_url": obj_data.get("callback_url"),
                "system_name": obj_data.get("system_name"),
                "service_code": obj_data.get("service_code"),
                "status": "active",
                "comment": response.get("statusMessage"),
            }
        )

    def update_subscription(self, obj_id: str, obj_data: dict):
        subscription = self.subscription_repository.find_by_id(obj_id=obj_id)
        response = self.mtn_ussd_service.update_subscription(
            obj_data={
                "subscription_id": subscription.provider_subscription_id,
                "service_code": obj_data.get("service_code")
                or subscription.service_code,
                "callback_url": obj_data.get("callback_url")
                or subscription.callback_url,
                "system_name": subscription.system_name,
                "app_key": subscription.provider_app_id,
            }
        )
        return self.subscription_repository.update_by_id(
            obj_id=subscription.id,
            obj_in={
                "callback_url": obj_data.get("callback_url"),
                "service_code": obj_data.get("service_code"),
                "comment": response.get("statusMessage"),
            },
        )

    def deactivate_subscription(self, obj_id: str):
        subscription = self.subscription_repository.find_by_id(obj_id=obj_id)
        response = self.mtn_ussd_service.unsubscribe(
            obj_data={
                "subscription_id": subscription.provider_subscription_id,
                "app_key": subscription.provider_app_id,
            }
        )
        self.subscription_repository.update_by_id(
            obj_id=subscription.id,
            obj_in={
                "status": "unsubscribed",
                "comment": response.get("statusMessage"),
            },
        )
        return None
