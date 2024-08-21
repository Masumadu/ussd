from typing import Optional

import requests
from fastapi.logger import logger
from requests import Response, exceptions

from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from config import settings

SUBSCRIBE_URL = f"{settings.mtn_ussd_base_url}/messages/ussd/subscription"


class MtnUssdService(UssdServiceInterface):
    def subscribe(self, obj_data: dict):
        """subscribes to receive ussd messages"""
        response: Response = self.send_request_to_mtn(
            url=SUBSCRIBE_URL,
            method="post",
            json_={
                "serviceCode": obj_data.get("service_code"),
                "callbackUrl": obj_data.get("callback_url"),
                "targetSystem": obj_data.get("system_name"),
            },
            headers=self.request_headers(app_key=obj_data.get("app_key")),
        )
        return response.json()

    def unsubscribe(self, obj_data: dict):
        """unsubscribe from receiving ussd messages"""
        response: Response = self.send_request_to_mtn(
            url=f"{SUBSCRIBE_URL}/{obj_data.get('subscription_id')}",
            method="delete",
            headers=self.request_headers(app_key=obj_data.get("app_key")),
        )
        return response.json()

    def update_subscription(self, obj_data: dict):
        """update subscription details"""
        response: Response = self.send_request_to_mtn(
            url=f"{SUBSCRIBE_URL}/{obj_data.get('subscription_id')}",
            method="patch",
            json_={
                "serviceCode": obj_data.get("service_code"),
                "callbackUrl": obj_data.get("callback_url"),
                "targetSystem": obj_data.get("system_name"),
            },
            headers=self.request_headers(app_key=obj_data.get("app_key")),
        )
        return response.json()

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
    def proceed(self, menu: str, session: dict):
        """proceeds to the next prompt"""
        return self.send_message(ussd_string=menu, input_required=True)

    def end(self, menu: str, session: dict):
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
    def request_headers(self, app_key: str) -> dict:
        return {"Content-Type": "application/json", "x-api-key": app_key}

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
