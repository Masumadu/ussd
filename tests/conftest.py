from unittest.mock import Mock

import pytest

from app import create_app
from app.services import RedisService


@pytest.fixture(scope="module")
def app():
    app = create_app()
    yield app


@pytest.fixture(scope="module")
def redis_instance():
    redis = RedisService()
    yield redis


@pytest.fixture(scope="module")
def persistent_mock():
    mock = Mock()
    return mock
