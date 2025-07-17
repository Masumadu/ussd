from fastapi.logger import logger
from redis.exceptions import RedisError

from app.core.exceptions import exception_message
from app.core.service_interfaces import CacheServiceInterface
from app.providers import RedisGenericProvider, RedisSentinelProvider
from config import settings


class RedisService(CacheServiceInterface):
    def __init__(self):
        if settings.redis_sentinel:
            self.redis = RedisSentinelProvider()
        else:
            self.redis = RedisGenericProvider()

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
            return None

    def delete(self, name: str):
        try:
            self.redis.delete(self.stringify(name))
            return True
        except RedisError as exc:
            logger.critical(msg=exception_message(error="RedisError", message=str(exc)))
            return False

    def get_client(self):
        return self.redis.get_client()

    # noinspection PyMethodMayBeStatic
    def stringify(self, key: str):
        return str(key) if not isinstance(key, str) else key
