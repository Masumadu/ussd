import abc
from typing import Any


class UssdServiceInterface(metaclass=abc.ABCMeta):
    @classmethod
    def __subclasshook__(cls, subclass):
        return (
            hasattr(subclass, "proceed")
            and callable(subclass.proceed)
            and hasattr(subclass, "end")
            and callable(subclass.end)
        )

    @abc.abstractmethod
    def proceed(self, menu: Any, session: dict):
        """
        :param menu: menu to show to the user
        :param session: the user's session
        :return:
        """
        raise NotImplementedError

    @abc.abstractmethod
    def end(self, menu: Any, session: dict):
        """
        :param menu: menu to show to the user
        :param session: the user's session
        :return:
        """
        raise NotImplementedError
