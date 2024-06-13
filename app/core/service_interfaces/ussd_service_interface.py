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
            and hasattr(subclass, "menu_text")
            and callable(subclass.menu_text)
        )

    @abc.abstractmethod
    def proceed(self, menu: Any):
        """
        :param menu: menu to show to the user
        :return:
        """
        raise NotImplementedError

    @abc.abstractmethod
    def end(self, menu: Any):
        """
        :param menu: menu to show to the user
        :return:
        """
        raise NotImplementedError

    @abc.abstractmethod
    def format_menu(self, menu: dict):
        """
        :param menu: format menu to telco requirement
        :return:
        """
        raise NotImplementedError
