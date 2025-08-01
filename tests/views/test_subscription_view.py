from unittest import mock

from tests.base_test_case import BaseTestCase


class TestDeliveryReportView(BaseTestCase):
    async def test_get_subscriptions(self):
        with self.test_client as test_client:
            response = test_client.get("/subscription", headers=self.headers)
        response_data = response.json()
        self.assertIsNotNone(response_data)
        self.assertEquals(response.status_code, 200)
        self.assertIsInstance(response_data, list)

    async def test_subscribe(self):
        with mock.patch(
            "app.services.mtn_ussd_service.httpx.AsyncClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.__aenter__.return_value = self.mock_client
            self.mock_client.request.return_value = self.subscribe()
            with self.test_client as test_client:
                response = test_client.post(
                    "/subscription",
                    headers=self.headers,
                    json=self.subscription_data.subscribe,
                )
                response_data = response.json()
                self.assertIsNotNone(response_data)
                self.assertEquals(response.status_code, 200)
                self.assertIsInstance(response_data, dict)

    async def test_update_subscribe(self):
        with mock.patch(
            "app.services.mtn_ussd_service.httpx.AsyncClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.__aenter__.return_value = self.mock_client
            self.mock_client.request.return_value = self.subscribe()
            with self.test_client as test_client:
                response = test_client.patch(
                    f"/subscription/{self.subscription_model.id}",
                    headers=self.headers,
                    json=self.subscription_data.update,
                )
                response_data = response.json()
                self.assertIsNotNone(response_data)
                self.assertEquals(response.status_code, 200)
                self.assertIsInstance(response_data, dict)

    async def test_delete_subscribe(self):
        with mock.patch(
            "app.services.mtn_ussd_service.httpx.AsyncClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.__aenter__.return_value = self.mock_client
            self.mock_client.request.return_value = self.subscribe()
            with self.test_client as test_client:
                response = test_client.delete(
                    f"/subscription/{self.subscription_model.id}", headers=self.headers
                )
                self.assertTrue(response.status_code, 204)
