from app.core.exceptions import AppException
from app.services import NewgasService


class DepositController:
    def __init__(self, newgas_service: NewgasService):
        self.newgas_service = newgas_service

    async def deposit_cylinders(self, data: dict):
        """Handles ussd calls to NewGas for customer deposits"""
        try:
            return await self.newgas_service.get_customer_deposits(data)
        except AppException.BadRequestException:
            return [], []
