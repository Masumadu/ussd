import uuid
from typing import List

import pinject
from fastapi import APIRouter, Depends, status

from app.controllers import SubscriptionController
from app.repositories import SubscriptionRepository
from app.schema import (
    AddSubscriptionSchema,
    SubscriptionSchema,
    UpdateSubscriptionSchema,
)
from app.services import MtnUssdService, RedisService
from app.utils import TokenAuthentication

obj_graph = pinject.new_object_graph(
    modules=None,
    classes=[SubscriptionRepository, MtnUssdService, RedisService],
)
subscription_controller: SubscriptionController = obj_graph.provide(
    SubscriptionController
)

subscription_router = APIRouter()


@subscription_router.get(
    "/subscription",
    response_model=List[SubscriptionSchema],
    dependencies=[Depends(TokenAuthentication())],
)
async def get_subscriptions():
    """Returns all ussd subscriptions"""
    return await subscription_controller.get_subscriptions()


@subscription_router.post(
    "/subscription",
    response_model=SubscriptionSchema,
    dependencies=[Depends(TokenAuthentication())],
)
async def subscribe(payload: AddSubscriptionSchema):
    """Subscribe to receive ussd requests"""
    return await subscription_controller.subscribe(payload.model_dump())


@subscription_router.patch(
    "/subscription/{subscription_id}",
    response_model=SubscriptionSchema,
    dependencies=[Depends(TokenAuthentication())],
)
async def update_subscribe(
    subscription_id: uuid.UUID, payload: UpdateSubscriptionSchema
):
    """Update a subscription"""
    return await subscription_controller.update_subscription(
        str(subscription_id), payload.model_dump()
    )


@subscription_router.delete(
    "/subscription/{subscription_id}",
    dependencies=[Depends(TokenAuthentication())],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deactivate_subscription(subscription_id: uuid.UUID):
    """Deactivate a subscription"""
    return await subscription_controller.deactivate_subscription(str(subscription_id))
