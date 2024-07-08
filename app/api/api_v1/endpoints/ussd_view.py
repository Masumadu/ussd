import pinject
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from loguru import logger

from app.controllers import (
    AccountController,
    AfricaTalkingController,
    AirtelTigoUssdController,
    CustomerCareController,
    DepositController,
    MtnUssdController,
    OrderController,
    RefillController,
    RegisteredUserController,
    TelecelUssdController,
    UnregisteredUserController,
    UpgradeController,
    UssdController,
)
from app.repositories import (
    SubscriptionRepository,
    UserAddressRepository,
    UserDepositRepository,
    UserRepository,
)
from app.schema import MtnUssdInboundSchema
from app.services import (
    AfricaTalkingService,
    AirtelTigoUssdService,
    MtnUssdService,
    NewgasService,
    RedisService,
    TelecelUssdService,
)
from app.utils import AfricaTalkingSessionHandler, MtnSessionHandler

obj_graph = pinject.new_object_graph(
    modules=None,
    classes=[
        UssdController,
        UserRepository,
        RedisService,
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
        UserDepositRepository,
        UserAddressRepository,
        SubscriptionRepository,
        NewgasService,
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
    logger.info(f"request from mtn {await request.body()}")
    response = ussd_controller.mtn(
        session_id=request.state.session_id, phone=request.state.phone
    )
    return JSONResponse(content=response, status_code=200)


@ussd_router.post("/telecel")
async def telecel_callback(request: Request):
    """Handles post call from Telecel"""
    # response = ussd_controller.telecel(
    #     session_id=request.state.session_id, phone=request.state.phone
    # )
    return JSONResponse(content={"status": "success"}, status_code=200)


@ussd_router.post("/at")
async def airtel_tigo_callback(request: Request):
    """Handles post call from AirtelTigo"""
    # response = ussd_controller.airtel_tigo(
    #     session_id=request.state.session_id, phone=request.state.phone
    # )
    return JSONResponse(content={"status": "success"}, status_code=200)
