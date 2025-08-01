import uuid


class UssdSubscriptionTestData:
    @property
    def existing_subscription(self):
        return {
            "provider_name": "mtn",
            "provider_app_id": str(uuid.uuid4()),
            "provider_subscription_id": str(uuid.uuid4()),
            "callback_url": "http://test.com",
            "system_name": "newgas",
            "service_code": "815",
            "status": "string",
            "comment": "string",
        }

    @property
    def subscribe(self):
        return {
            "provider_name": "mtn",
            "service_code": "712",
            "callback_url": "http://callback",
            "system_name": "terminals",
            "provider_app_id": str(uuid.uuid4()),
        }

    @property
    def update(self):
        return {"callback_url": "http://callback"}
