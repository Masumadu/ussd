from app.core.exceptions import AppException
from app.services import NewgasService


class DepositController:
    def __init__(self, newgas_service: NewgasService):
        self.newgas_service = newgas_service

    def deposit_cylinders(self, user_id: str, phone: str, address_id):
        """Handles ussd calls to NewGas for customer deposits"""
        try:
            return self.newgas_service.get_customer_deposits(
                user_id=user_id, phone=phone, address_id=address_id
            )
        except AppException.BadRequestException:
            return [], []
