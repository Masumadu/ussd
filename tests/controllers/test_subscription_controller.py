from unittest import mock

from app.models import SubscriptionModel
from tests.base_test_case import BaseTestCase


class TestSubscriptionController(BaseTestCase):
    async def test_get_all_subscription(self):
        result = await self.subscription_controller.get_subscriptions()

        self.assertIsNotNone(result)
        self.assertIsInstance(result, list)
        self.assertTrue(all(isinstance(item, SubscriptionModel) for item in result))

    async def test_subscribe(self):
        with mock.patch(
            "app.services.mtn_ussd_service.httpx.AsyncClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.__aenter__.return_value = self.mock_client
            self.mock_client.request.return_value = self.subscribe()
            result = await self.subscription_controller.subscribe(
                obj_data=self.subscription_data.subscribe
            )
        self.assertIsNotNone(result)
        self.assertIsInstance(result, SubscriptionModel)

    async def test_update_subscribe(self):
        with mock.patch(
            "app.services.mtn_ussd_service.httpx.AsyncClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.__aenter__.return_value = self.mock_client
            self.mock_client.request.return_value = self.subscribe()
            result = await self.subscription_controller.update_subscription(
                obj_id=self.subscription_model.id,
                obj_data=self.subscription_data.update,
            )
        self.assertIsNotNone(result)
        self.assertIsInstance(result, SubscriptionModel)

    async def test_deactivate_subscribe(self):
        with mock.patch(
            "app.services.mtn_ussd_service.httpx.AsyncClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.__aenter__.return_value = self.mock_client
            self.mock_client.request.return_value = self.subscribe()
            result = await self.subscription_controller.deactivate_subscription(
                obj_id=self.subscription_model.id
            )
        self.assertIsNone(result)
