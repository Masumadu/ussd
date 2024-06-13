import pinject
from fastapi import APIRouter, Request

from app.controllers import (
    AccountController,
    AfricaTalkingController,
    CustomerCareController,
    DepositController,
    OrderController,
    RefillController,
    RegisteredUserController,
    UnregisteredUserController,
    UpgradeController,
    UssdController,
)
from app.repositories import UserRepository
from app.services import RedisService

obj_graph = pinject.new_object_graph(
    modules=None,
    classes=[
        UssdController,
        UnregisteredUserController,
        UserRepository,
        RedisService,
        AfricaTalkingController,
        RegisteredUserController,
        DepositController,
        OrderController,
        AccountController,
        CustomerCareController,
        RefillController,
        UpgradeController,
    ],
)
ussd_controller: UssdController = obj_graph.provide(UssdController)

ussd_router = APIRouter()


@ussd_router.post("/africa-talking")
async def africa_talking_callback(request: Request):
    """Handles post call back from AT"""
    return ussd_controller.africa_talking(
        session_id=request.state.session_id, phone=request.state.phone
    )


@ussd_router.post("/mtn")
async def mtn_callback(request: Request):
    """Handles post call back from AT"""
    return ussd_controller.africa_talking(
        session_id=request.state.session_id, phone=request.state.phone
    )


@ussd_router.post("/telecel")
async def telecel_callback(request: Request):
    """Handles post call back from AT"""
    return ussd_controller.africa_talking(
        session_id=request.state.session_id, phone=request.state.phone
    )


@ussd_router.post("/at")
async def airtel_tigo_callback(request: Request):
    """Handles post call back from AT"""
    return ussd_controller.africa_talking(
        session_id=request.state.session_id, phone=request.state.phone
    )
