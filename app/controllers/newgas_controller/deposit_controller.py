from app.core.exceptions import AppException
from app.services import NewgasService


class DepositController:
    def __init__(self, newgas_service: NewgasService):
        self.newgas_service = newgas_service

    def get_deposits(self, customer: dict):
        """Handles ussd calls to NewGas for customer deposits"""
        try:
            return self.newgas_service.get_customer_deposits(customer=customer)
        except AppException.BadRequestException:
            return [], []
