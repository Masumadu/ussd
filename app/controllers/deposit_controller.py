from app.core.exceptions import AppException
from app.services import NewgasCrmService


class DepositController:
    def __init__(self, newgas_crm_service: NewgasCrmService):
        self.newgas_service = newgas_crm_service

    def deposit_cylinders(self, phone: str):
        """Handles ussd calls to NewGas for customer deposits"""
        try:
            return self.newgas_service.get_customer_deposits(phone=phone)
        except AppException.BadRequestException:
            return [], []
