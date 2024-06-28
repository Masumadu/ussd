import json
from typing import Optional

import requests
from requests import Response, exceptions

from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from config import settings

from .redis_service import RedisService

SUBSCRIBE_URL = f"{settings.mtn_ussd_base_url}/messages/ussd/subscription"
OUT_BOUND_URL = f"{settings.mtn_ussd_base_url}/messages/ussd/outbound"
SUBSCRIPTION_KEY = f"{settings.mtn_ussd_app_key}_subscription"
MESSAGE_TYPE = {
    0: "begin",
    1: "continue",
    2: "end",
    3: "notification",
    4: "cancel",
    5: "timeout",
}


class MtnUssdService(UssdServiceInterface):
    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service
        self.subscription = json.loads(self.redis_service.get(SUBSCRIPTION_KEY) or "{}")
        if not self.subscription:
            self.subscribe()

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

    def subscribe(self):
        """subscribes to receive ussd messages"""
        payload = {
            "serviceCode": "815",
            "callbackUrl": settings.mtn_ussd_callback_url,
            "targetSystem": "NewGas Ussd",
        }
        response: Response = self.send_request_to_mtn(
            url=SUBSCRIBE_URL,
            method="post",
            json_=payload,
            headers=self.request_headers(
                values={"x-api-key": settings.mtn_ussd_app_key}
            ),
        )
        json_data = response.json()
        self.redis_service.set(name=SUBSCRIPTION_KEY, value=json.dumps(json_data))
        return json_data

    def unsubscribe(self):
        """unsubscribe from receiving ussd messages"""
        subscription_id = self.subscription.get("data").get("id")
        response: Response = self.send_request_to_mtn(
            url=f"{SUBSCRIBE_URL}/{subscription_id}",
            method="delete",
            headers=self.request_headers(
                values={"x-api-key": settings.mtn_ussd_app_key}
            ),
        )
        json_data = response.json()
        self.redis_service.delete(SUBSCRIPTION_KEY)
        return json_data

    def update_subscription(self):
        """update subscription details"""
        subscription_id = self.subscription.get("data").get("id")
        response: Response = self.send_request_to_mtn(
            url=f"{SUBSCRIBE_URL}/{subscription_id}",
            method="patch",
            json_={
                "serviceCode": "815",
                "callbackUrl": settings.mtn_ussd_callback_url,
                "targetSystem": "NewGas Ussd",
            },
            headers=self.request_headers(
                values={"x-api-key": settings.mtn_ussd_app_key}
            ),
        )
        json_data = response.json()
        self.redis_service.set(name=SUBSCRIPTION_KEY, value=json.dumps(json_data))
        return json_data

    def send_message(self, msg_type: int, ussd_string: str, input_required: bool):
        """send ussd message to user"""
        message = {  # noqa
            "statusCode": "0000",
            "statusMessage": "SUCCESSFUL",
            "data": {
                "inboundResponse": ussd_string,
                "userInputRequired": input_required,
            },
        }
        payload = {
            "sessionId": "01235",
            "messageType": msg_type,
            "msisdn": "233247049596",
            "serviceCode": "815",
            "ussdString": ussd_string,
        }
        message_request: Response = self.send_request_to_mtn(
            url=OUT_BOUND_URL,
            method="post",
            headers={"x-api-key": settings.mtn_ussd_app_key},
            json_=payload,
        )
        print(message_request.json())
        ussd_gateway_response = {
            "statusCode": "0000",
            "statusMessage": "",
            "transactionId": "",
            "data": {
                "outboundResponse": "0000",
                "sessionId": "01235",
                "msisdn": "2341234567",
            },
            "_link": {"self": {"href": "https://api.mtn.com/v1/messages/ussd/send"}},
        }
        return ussd_gateway_response

    # noinspection PyMethodMayBeStatic
    def proceed(self, menu: str):
        """proceeds to the next prompt"""
        return self.send_message(msg_type=2, ussd_string=menu, input_required=True)

    def end(self, menu: str):
        """ends the ussd flow"""
        return self.send_message(msg_type=0, ussd_string=menu, input_required=False)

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

    def request_headers(
        self, values: dict, content_type: str = "application/json"
    ) -> dict:
        return {"Content-Type": content_type, **values}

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
            return response
        except exceptions.RequestException as exc:
            raise AppException.InternalServerException(
                error_message=f"MtnUssdError({exc})"
            )
