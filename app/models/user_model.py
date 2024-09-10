import base64
import uuid

import sqlalchemy as sa
from cryptography.fernet import Fernet
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from sqlalchemy.orm import relationship

from app.core.database import Base, get_db_session
from config import settings

from .base_model import BaseModel


class UserModel(Base, BaseModel):
    __tablename__ = "users"
    id = sa.Column(sa.UUID, primary_key=True, default=uuid.uuid4)
    name = sa.Column(sa.String)
    phone = sa.Column(sa.String, unique=True, index=True)
    pin_ = sa.Column("pin", sa.String)
    newgas_user_id = sa.Column(sa.String, index=True)
    newgas_lead_id = sa.Column(sa.String, index=True)
    is_kyc_completed = sa.Column(sa.Boolean, default=False)
    is_verified_by_newgas = sa.Column(sa.Boolean, default=False)
    is_active = sa.Column(sa.Boolean, default=False)
    last_active = sa.Column(sa.DateTime(timezone=True))
    address = relationship(
        "UserAddressModel", backref="user", lazy="joined", cascade="all, delete"
    )
    deposit = relationship("UserDepositModel", backref="user", lazy="joined")
    upgrades = relationship(
        "UserUpgradeModel", backref="user", lazy="joined", uselist=True
    )
    orders = relationship("UserOrderModel", backref="user", lazy="joined", uselist=True)

    def __repr__(self):
        return f"UserAccount({self.name})"

    @property
    def pin(self):
        return self.pin_

    @pin.setter
    def pin(self, value):
        # reminder: generate a key for encrypting pin
        key = UserModel.generate_key_from_string(
            salt=settings.keycloak_client_id,
            passphrase=f"{settings.keycloak_client_id[::-1]}",
        )
        # reminder: encrypt pin
        self.pin_ = UserModel.encrypt_text(key=key, text=value)

    # noinspection PyMethodMayBeStatic
    @staticmethod
    def generate_key_from_string(salt, passphrase):
        # reminder: generate a passphrase and salt for encryption key
        passphrase = passphrase.encode("utf-8")
        salt = salt.encode("utf-8")[-1:]
        # reminder: derive the key using PBKDF2
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=default_backend(),
        )
        key = kdf.derive(passphrase)
        # reminder: return a url-safe base64-encoded key as a string
        return base64.urlsafe_b64encode(key).decode("utf-8")

    # noinspection PyMethodMayBeStatic
    @staticmethod
    def encrypt_text(key: str, text: str):
        cipher_suite = Fernet(key)
        raw_encryption = cipher_suite.encrypt(text.encode("utf-8"))
        return base64.urlsafe_b64encode(raw_encryption).decode("utf-8")

    @staticmethod
    def decrypt_text(passphrase: str, encrypted_text: str):
        # reminder: generate key for decrypting text
        key = UserModel.generate_key_from_string(
            salt=settings.secret_key, passphrase=f"{settings.secret_key}{passphrase}"
        )
        cipher_suite = Fernet(key)
        convert_to_byte = base64.urlsafe_b64decode(encrypted_text.encode("utf-8"))
        return cipher_suite.decrypt(convert_to_byte).decode("utf-8")

    @classmethod
    def query_by_phone(cls, phone: str):
        with get_db_session() as db_session:
            result = db_session.query(cls).filter(cls.phone == phone).first()
        return result
