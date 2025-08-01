import os
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app import constants, create_app
from app.controllers import BaseMenuController, SubscriptionController
from app.core.database import Base, engine, get_db_session
from app.models import SubscriptionModel
from app.repositories import SubscriptionRepository
from app.services import MtnUssdService, RedisService
from tests.data import (
    UssdInputTestCasesData,
    UssdSubscriptionTestData,
    UssdTestData,
)
from tests.utils import MockCrmService, MockSideEffects


class BaseTestCase(IsolatedAsyncioTestCase, MockSideEffects):
    def create_app(self):
        app_env = os.getenv("APP_ENV")
        assert app_env == constants.TESTING_ENVIRONMENT, "set APP_ENV=testing"
        app = create_app()
        return app

    def instantiate_classes(self):
        self.redis_service = RedisService()
        self.mock_crm_service = MockCrmService()
        self.base_menu = BaseMenuController(self.redis_service)
        self.subscription_repository = SubscriptionRepository()
        self.mtn_ussd_service = MtnUssdService()
        self.subscription_controller = SubscriptionController(
            subscription_repository=self.subscription_repository,
            mtn_ussd_service=self.mtn_ussd_service,
        )

    def setup_test_data(self):
        self.headers = {"token": "R2VMIFy8J5KiMszA8b"}
        self.ussd_test_data = UssdTestData()
        self.ussd_input_test_cases = UssdInputTestCasesData()

    def setup_patches(self):
        bug_report = patch("app.core.log.MailHandler.send_mail")
        self.addCleanup(bug_report.stop)
        bug_report.start()

    def setUp(self):
        """
        Will be called before every test
        """
        self.instantiate_classes()
        self.redis_service.get_client().flushdb()
        self.setup_test_data()
        self.setup_patches()
        self.test_client = TestClient(self.create_app())

    async def _create_tables(self):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def _drop_tables(self):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    async def commit_data_model(self, model):
        async with get_db_session() as db_session:
            db_session.add(model)
            await db_session.commit()
            await db_session.refresh(model)

    async def setup_async_test_data(self):
        await self._create_tables()
        self.subscription_data = UssdSubscriptionTestData()
        self.subscription_model = SubscriptionModel(
            **self.subscription_data.existing_subscription
        )
        await self.commit_data_model(self.subscription_model)

    async def setup_async_patches(self):
        self.mock_client = AsyncMock(spec=httpx.AsyncClient)
        patch_client = patch(
            "app.services.async_http_service.httpx.AsyncClient",
            return_value=self.mock_client,
        )
        self.addCleanup(patch_client.stop)
        patch_client.start()
        patch_subscribe_client = patch(
            "app.services.mtn_ussd_service.httpx.AsyncClient",
            return_value=self.mock_client,
        )
        self.addCleanup(patch_subscribe_client.stop)
        patch_subscribe_client.start()

    async def asyncSetUp(self):
        await self._drop_tables()
        await self.setup_async_test_data()
        await self.setup_async_patches()

    def tearDown(self):
        """
        Will be called after every test
        """
        self.redis_service.get_client().flushdb()

    async def asyncTearDown(self):
        await self._drop_tables()
