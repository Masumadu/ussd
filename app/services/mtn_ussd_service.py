from typing import Optional

import requests
from fastapi.logger import logger
from requests import Response, exceptions

from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from app.models import SubscriptionModel
from app.repositories import SubscriptionRepository
from config import settings

from .redis_service import RedisService

SUBSCRIBE_URL = f"{settings.mtn_ussd_base_url}/messages/ussd/subscription"


class MtnUssdService(UssdServiceInterface):
    def __init__(
        self,
        redis_service: RedisService,
        subscription_repository: SubscriptionRepository,
    ):
        self.redis_service = redis_service
        self.subscription_repository = subscription_repository
        self.system_name = "NewGas"
        self.provider_name = "mtn"
        self.callback_url = f"{settings.ussd_callback_url}/mtn"

    def get_token(self):
        data = {
            "client_id": settings.mtn_ussd_app_key,
            "client_secret": settings.mtn_ussd_app_key,
        }
        response: Response = self.send_request_to_mtn(
            url="TOKEN_URL",
            method="post",
            data=data,
            headers=self.request_headers(
                values={"x-api-key": settings.mtn_ussd_app_key}
            ),
        )
        json_data = response.json()
        access_token = json_data.get("access_token")
        self.redis_service.set(
            name="TOKEN_KEY", value=access_token, ex=json_data.get("expires_in")
        )
        return access_token

    def check_subscription(self):
        if not self.subscription_repository.find_all(
            {"provider_app_id": settings.mtn_ussd_app_key}
        ):
            self.subscribe()
        else:
            self.update_subscription()
        return None

    def subscribe(self):
        """subscribes to receive ussd messages"""
        response: Response = self.send_request_to_mtn(
            url=SUBSCRIBE_URL,
            method="post",
            json_={
                "serviceCode": settings.ussd_code,
                "callbackUrl": self.callback_url,
                "targetSystem": self.system_name,
            },
            headers=self.request_headers(
                values={"x-api-key": settings.mtn_ussd_app_key}
            ),
        )
        response_data = response.json()
        return self.subscription_repository.create(
            obj_in={
                "provider_name": self.provider_name,
                "provider_app_id": settings.mtn_ussd_app_key,
                "provider_subscription_id": response_data.get(
                    "data", {"id": "dlfkj"}
                ).get("id"),
                "callback_url": self.callback_url,
                "system_name": self.system_name,
                "service_code": settings.ussd_code,
                "status": "subscribed",
                "comment": response_data.get("statusMessage"),
            }
        )

    def unsubscribe(self, subscription: SubscriptionModel):
        """unsubscribe from receiving ussd messages"""
        response: Response = self.send_request_to_mtn(
            url=f"{SUBSCRIBE_URL}/{subscription.provider_subscription_id}",
            method="delete",
            headers=self.request_headers(
                values={"x-api-key": settings.mtn_ussd_app_key}
            ),
        )
        response_data = response.json()
        return self.subscription_repository.update_by_id(
            obj_id=subscription.id,
            obj_in={
                "status": "unsubscribed",
                "comment": response_data.get("statusMessage"),
            },
        )

    def update_subscription(self):
        """update subscription details"""
        try:
            subscription = self.subscription_repository.find(
                {
                    "provider_app_id": settings.mtn_ussd_app_key,
                    "service_code": settings.ussd_code,
                }
            )
            if (
                subscription.service_code != settings.ussd_code
                or subscription.callback_url != self.callback_url
            ):
                response: Response = self.send_request_to_mtn(
                    url=f"{SUBSCRIBE_URL}/{subscription.provider_subscription_id}",
                    method="patch",
                    json_={
                        "serviceCode": settings.ussd_code,
                        "callbackUrl": self.callback_url,
                        "targetSystem": self.system_name,
                    },
                    headers=self.request_headers(
                        values={"x-api-key": settings.mtn_ussd_app_key}
                    ),
                )
                response_data = response.json()
                return self.subscription_repository.update_by_id(
                    obj_id=subscription.id,
                    obj_in={
                        "service_code": settings.ussd_code,
                        "callback_url": self.callback_url,
                        "comment": response_data.get("statusMessage"),
                    },
                )
        except AppException.NotFoundException:
            subscription = self.subscription_repository.find(
                {"provider_app_id": settings.mtn_ussd_app_key, "status": "subscribed"}
            )
            self.unsubscribe(subscription)
            return self.subscribe()

    # noinspection PyMethodMayBeStatic
    def send_message(self, ussd_string: str, input_required: bool):
        """send ussd message to user"""
        return {
            "statusCode": "0000",
            "statusMessage": "SUCCESSFUL",
            "data": {
                "inboundResponse": ussd_string,
                "userInputRequired": input_required,
            },
        }

    # noinspection PyMethodMayBeStatic
    def proceed(self, menu: str):
        """proceeds to the next prompt"""
        return self.send_message(ussd_string=menu, input_required=True)

    def end(self, menu: str):
        """ends the ussd flow"""
        return self.send_message(ussd_string=menu, input_required=False)

    # noinspection PyMethodMayBeStatic
    def format_menu(self, menu: dict):
        menu_text = ""
        for key, value in menu.items():
            if key == "header":
                if isinstance(value, list):
                    for index, data in enumerate(value):
                        if index == len(value) - 1:
                            menu_text += f"{data}\n\n"
                        else:
                            menu_text += f"{data}\n"
                else:
                    menu_text += f"{value}\n\n"
            else:
                menu_text += f"{key}. {value}\n"
        return menu_text

    # noinspection PyMethodMayBeStatic
    def request_headers(
        self, values: dict, content_type: str = "application/json"
    ) -> dict:
        return {"Content-Type": content_type, **values}

    # noinspection PyMethodMayBeStatic
    def send_request_to_mtn(
        self,
        url: str,
        method: str,
        headers: Optional[dict] = None,
        json_: Optional[dict] = None,
        data: Optional[dict] = None,
    ) -> Response:
        """
        Sends a request to the mtn ussd server.

        :param method: HTTP method for the request.
        :type method: str
        :param url: URL of the request.
        :type url: str
        :param headers: Headers for the request.
        :type headers: dict
        :param json_: JSON data for the request body.
        :type json_: dict
        :param data: Data for the request body.
        :type data: dict

        :return: Response object from the Ussd server.
        :rtype: Response

        :raises AppException.ServiceRequestException: If an error occurs
        while connecting to the Ussd server.
        """

        try:
            response = requests.request(
                method=method, url=url, headers=headers, json=json_, data=data
            )
            if response.status_code >= 300:
                raise AppException.InternalServerException(
                    error_message=f"MtnUssdError({response.json()})"
                )
            logger.info(f"{response.json()}")
            return response
        except exceptions.RequestException as exc:
            raise AppException.InternalServerException(
                error_message=f"MtnUssdError({exc})"
            )
