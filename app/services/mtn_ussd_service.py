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
TOKEN_URL = (
    f"{settings.mtn_ussd_token_url}/oauth/access_token?grant_type='client_credential'"
)
SUBSCRIPTION_KEY = f"{settings.mtn_ussd_app_key}_subscription"
TOKEN_KEY = f"{settings.mtn_ussd_app_key}_token"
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

    def get_token(self):
        data = {
            "client_id": settings.mtn_ussd_app_key,
            "client_secret": settings.mtn_ussd_app_key,
        }
        response: Response = self.send_request_to_mtn(
            url=TOKEN_URL,
            method="post",
            data=data,
            headers=self.get_headers(content_type="application/x-www-form-urlencoded"),
        )
        json_data = response.json()
        access_token = json_data.get("access_token")
        self.redis_service.set(
            name=TOKEN_KEY, value=access_token, ex=json_data.get("expires_in")
        )
        print(json_data)
        return access_token

    def subscribe(self):
        """subscribes to receive ussd messages"""
        payload = {
            "serviceCode": "*1234*356#",
            "callbackUrl": "http://10.138.40.69:11400/xportal/services/NetworkNotify",
            "targetSystem": "AYO",
        }
        response: Response = self.send_request_to_mtn(
            url=SUBSCRIBE_URL,
            method="post",
            json=payload,
            headers=self.get_headers(auth=True),
        )
        json_data = response.json()
        self.redis_service.set(name=SUBSCRIPTION_KEY, value=json.dumps(json_data))
        print("response after subscription ", json_data)
        return json_data

    def unsubscribe(self):
        """unsubscribe from receiving ussd messages"""
        subscription = json.loads(self.redis_service.get(SUBSCRIPTION_KEY))
        subscription_id = subscription.get("data").get("subscriptionId")
        response: Response = self.send_request_to_mtn(
            url=f"{SUBSCRIBE_URL}/{subscription_id}",
            method="delete",
            headers=self.get_headers(),
        )
        json_data = response.json()
        self.redis_service.delete(SUBSCRIPTION_KEY)

        return json_data

    def send_message(self, msg_type: int, ussd_string: str):
        """send ussd message to user"""
        if not self.redis_service.get(SUBSCRIPTION_KEY):
            self.subscribe()
        payload = {
            "sessionId": "01235",
            "messageType": msg_type,
            "msisdn": "2252312345",
            "serviceCode": "321123",
            "ussdString": ussd_string,
        }
        message_request: Response = self.send_request_to_mtn(
            url=OUT_BOUND_URL, method="post", headers=self.get_headers(), json=payload
        )
        message_request.json()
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
        return self.send_message(msg_type=2, ussd_string=menu)

    def end(self, menu: str):
        """ends the ussd flow"""
        return self.send_message(msg_type=0, ussd_string=menu)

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

    def get_headers(self, content_type="application/json", auth: bool = False) -> dict:
        headers = {"Content-Type": content_type}
        if auth:
            bearer_token: str = (
                self.redis_service.get(settings.mtn_app_key) or self.get_token()
            )
            headers["Authorization"] = f"Bearer {bearer_token}"
        return headers

    def send_request_to_mtn(
        self,
        url: str,
        method: str,
        headers: Optional[dict] = None,
        json: Optional[dict] = None,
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
        :param json: JSON data for the request body.
        :type json: dict
        :param data: Data for the request body.
        :type data: dict

        :return: Response object from the Ussd server.
        :rtype: Response

        :raises AppException.ServiceRequestException: If an error occurs
        while connecting to the Ussd server.
        """

        try:
            response = requests.request(
                method=method, url=url, headers=headers, json=json, data=data
            )
            if response.status_code >= 300:
                raise AppException.InternalServerException(
                    internal_code=400, error_message=f"MtnUssdError({response.json()})"
                )
            return response
        except exceptions.RequestException as exc:
            raise AppException.InternalServerException(
                internal_code=400, error_message=f"MtnUssdError({exc})"
            )
