from fastapi.logger import logger
from redis.exceptions import RedisError

from app.core.exceptions import exception_message
from app.core.service_interfaces import CacheServiceInterface
from app.providers import RedisGenericProvider, RedisSentinelProvider
from config import settings


class RedisService(CacheServiceInterface):
    def __init__(
        self,
        redis_sentinel_provider: RedisSentinelProvider,
        redis_generic_provider: RedisGenericProvider,
    ):
        if settings.redis_sentinel:
            self.redis = redis_sentinel_provider
        else:
            self.redis = redis_generic_provider

    def set(self, name: str, value: str, ex: int = None):
        try:
            self.redis.set(name, value, ex)
            return True
        except RedisError as exc:
            logger.critical(msg=exception_message(error="RedisError", message=str(exc)))
            return False

    def get(self, name: str):
        try:
            data = self.redis.get(self.stringify(name))
            return data if data else None
        except RedisError as exc:
            logger.critical(msg=exception_message(error="RedisError", message=str(exc)))
            return False

    def delete(self, name: str):
        try:
            self.redis.delete(self.stringify(name))
            return True
        except RedisError as exc:
            logger.critical(msg=exception_message(error="RedisError", message=str(exc)))
            return False

    # noinspection PyMethodMayBeStatic
    def stringify(self, key: str):
        return str(key) if not isinstance(key, str) else key
