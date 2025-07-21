from typing import Optional

import httpx
from fastapi.logger import logger
from httpx import HTTPError, Response

from app.core.exceptions import AppException
from app.core.service_interfaces import UssdServiceInterface
from config import settings

SUBSCRIBE_URL = f"{settings.mtn_ussd_base_url}/messages/ussd/subscription"


class MtnUssdService(UssdServiceInterface):
    async def subscribe(self, obj_data: dict):
        """subscribes to receive ussd messages"""
        response: Response = await self.send_request_to_mtn(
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

    async def unsubscribe(self, obj_data: dict):
        """unsubscribe from receiving ussd messages"""
        response: Response = await self.send_request_to_mtn(
            url=f"{SUBSCRIBE_URL}/{obj_data.get('subscription_id')}",
            method="delete",
            headers=self.request_headers(app_key=obj_data.get("app_key")),
        )
        return response.json()

    async def update_subscription(self, obj_data: dict):
        """update subscription details"""
        response: Response = await self.send_request_to_mtn(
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
    def request_headers(self, app_key: str) -> dict:
        return {"Content-Type": "application/json", "x-api-key": app_key}

    # noinspection PyMethodMayBeStatic
    async def send_request_to_mtn(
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
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(settings.http_timeout)
            ) as http_client:
                response = await http_client.request(
                    url=url, method=method, headers=headers, json=json_, data=data
                )
            if response.status_code >= 300:
                if hasattr(response, "json"):
                    error = response.json()
                else:
                    error = response.text
                raise AppException.InternalServerException(
                    error_message=f"MtnUssdError({error})"
                )
            logger.info(f"{response.json()}")
            return response
        except HTTPError as exc:
            raise AppException.InternalServerException(
                error_message=f"MtnUssdError({exc})"
            )
