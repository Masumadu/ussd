import pinject
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, Response

from app.controllers import (
    AccountController,
    AfricaTalkingController,
    AirtelTigoUssdController,
    CustomerCareController,
    DepositController,
    MtnUssdController,
    OrderController,
    PurchaseController,
    RefillController,
    RegisteredUserController,
    TelecelUssdController,
    UnregisteredUserController,
    UpgradeController,
    UssdController,
)
from app.providers import RedisGenericProvider, RedisSentinelProvider
from app.repositories import (
    SubscriptionRepository,
    UserAddressRepository,
    UserOrderDeliveryRepository,
    UserOrderItemRepository,
    UserOrderRepository,
    UserRepository,
)
from app.schema import MtnUssdInboundSchema
from app.services import (
    AfricaTalkingService,
    AirtelTigoUssdService,
    KeycloakAuthService,
    MtnUssdService,
    NewgasService,
    RedisService,
    TelecelUssdService,
)
from app.utils import (
    AfricaTalkingSessionHandler,
    AirtelTigoSessionHandler,
    MtnSessionHandler,
    TelecelSessionHandler,
    airtel_tigo_inbound,
    airtel_tigo_outbound,
    telecel_inbound,
    telecel_outbound,
)

obj_graph = pinject.new_object_graph(
    modules=None,
    classes=[
        UssdController,
        UserRepository,
        RedisService,
        RedisSentinelProvider,
        RedisGenericProvider,
        AfricaTalkingService,
        AfricaTalkingController,
        UnregisteredUserController,
        RegisteredUserController,
        DepositController,
        OrderController,
        AccountController,
        CustomerCareController,
        RefillController,
        UpgradeController,
        MtnUssdController,
        MtnUssdService,
        TelecelUssdController,
        TelecelUssdService,
        AirtelTigoUssdController,
        AirtelTigoUssdService,
        UserAddressRepository,
        SubscriptionRepository,
        NewgasService,
        UserOrderRepository,
        UserOrderItemRepository,
        UserOrderDeliveryRepository,
        KeycloakAuthService,
        PurchaseController,
    ],
)
ussd_controller: UssdController = obj_graph.provide(UssdController)

ussd_router = APIRouter()


@ussd_router.post("/africa-talking", include_in_schema=False)
async def africa_talking_callback(
    request=Depends(AfricaTalkingSessionHandler()),  # noqa
):
    """Handles post call from AfricaTalking"""
    response = ussd_controller.africa_talking(
        session_id=request.state.session_id, phone=request.state.phone
    )
    return Response(content=response, media_type="text/plain", status_code=200)


@ussd_router.post("/mtn")
async def mtn_callback(
    payload: MtnUssdInboundSchema, request=Depends(MtnSessionHandler())  # noqa
):
    """Handles post call from Mtn"""
    response = ussd_controller.mtn(
        session_id=request.state.session_id,
        phone=request.state.phone,
        message_type=request.state.message_type,
    )
    return JSONResponse(content=response)


@ussd_router.post(
    "/telecel",
    openapi_extra={
        "requestBody": {
            "content": {
                "application/xml": {
                    "schema": {
                        "type": "object",
                        "format": "xml",
                        "xml": {"name": "ussdRequest"},
                    },
                    "example": telecel_inbound,
                }
            }
        }
    },
    responses={
        200: {
            "description": "Example description",
            "content": {
                "application/xml": {
                    "schema": {
                        "type": "object",
                        "format": "xml",
                        "xml": {"name": "ussdResponse"},
                    },
                    "example": telecel_outbound,
                },
                "application/json": None,
            },
        }
    },
)
async def telecel_callback(request=Depends(TelecelSessionHandler())):  # noqa
    """Handles post call from Telecel"""
    response = ussd_controller.telecel(
        session_id=request.state.session_id,
        phone=request.state.phone,
        message_type=request.state.message_type,
    )
    return Response(content=response, media_type="application/xml")


@ussd_router.post(
    "/at",
    openapi_extra={
        "requestBody": {
            "content": {
                "application/xml": {
                    "schema": {
                        "type": "object",
                        "format": "xml",
                        "xml": {"name": "USSDDynMenuRequest"},
                    },
                    "example": airtel_tigo_inbound,
                }
            }
        }
    },
    responses={
        200: {
            "description": "Example description",
            "content": {
                "application/xml": {
                    "schema": {
                        "type": "object",
                        "format": "xml",
                        "xml": {"name": "USSDDynMenuResponse"},
                    },
                    "example": airtel_tigo_outbound,
                },
                "application/json": None,
            },
        }
    },
)
async def airtel_tigo_callback(request=Depends(AirtelTigoSessionHandler())):  # noqa
    """Handles post call from AirtelTigo"""
    response = ussd_controller.airtel_tigo(
        session_id=request.state.session_id, phone=request.state.phone
    )
    return Response(content=response, media_type="application/xml")
