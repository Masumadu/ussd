from app.models import SubscriptionModel
from tests.base_test_case import BaseTestCase, get_db_session


class TestSubscriptionModel(BaseTestCase):
    async def test_subscription_model(self):
        async with get_db_session() as db_session:
            result = await db_session.get(SubscriptionModel, self.subscription_model.id)
        self.assertIsNotNone(result)
        self.assertTrue(hasattr(result, "id"))
        self.assertTrue(hasattr(result, "provider_name"))
        self.assertTrue(hasattr(result, "provider_app_id"))
        self.assertTrue(hasattr(result, "provider_subscription_id"))
        self.assertTrue(hasattr(result, "callback_url"))
        self.assertTrue(hasattr(result, "system_name"))
        self.assertTrue(hasattr(result, "service_code"))
        self.assertTrue(hasattr(result, "status"))
        self.assertTrue(hasattr(result, "comment"))
        self.assertTrue(hasattr(result, "created_at"))
        self.assertTrue(hasattr(result, "created_by"))
        self.assertTrue(hasattr(result, "updated_at"))
        self.assertTrue(hasattr(result, "updated_by"))
        self.assertTrue(hasattr(result, "is_deleted"))
        self.assertTrue(hasattr(result, "deleted_at"))
        self.assertTrue(hasattr(result, "deleted_by"))
