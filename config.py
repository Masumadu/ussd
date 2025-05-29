import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

from app import constants


class BaseConfig(BaseSettings):
    # General Application Settings
    app_env: str = constants.DEVELOPMENT_ENVIRONMENT
    app_name: str = constants.APPLICATION_NAME
    log_header: str = constants.LOG_HEADER
    cors_origins: str = "*"
    app_root: str = str(Path(__file__).parent)
    maintainer_mail_address: str = ""
    http_timeout: int = 10
    # Postgres Database Configuration
    db_host: str = ""
    db_user: str = ""
    db_password: str = ""
    db_name: str = ""
    db_port: str = ""
    db_ssl: bool = True
    db_connection_pool: bool = True
    # Redis Server Configuration
    redis_server: str = ""
    redis_port: str = ""
    redis_password: str = ""
    redis_sentinel: str = ""
    redis_sentinel_master: str = ""
    redis_sentinel_timeout: float = 0.1
    # Mail Server Configuration
    mail_server: str = ""
    mail_server_port: str = ""
    default_mail_sender: str = ""
    default_mail_sender_address: str = ""
    default_mail_sender_password: str = ""
    # AirtelTigo Integration
    at_callback_url: str = ""
    # NewGas Services Integration
    auth_service_base_url: str = ""
    location_service_base_url: str = ""
    order_service_base_url: str = ""
    product_service_base_url: str = ""
    # NewGas CRM Services Integration
    newgas_crm_base_url: str = ""
    newgas_crm_apikey: str = ""
    # Geographix Integration
    geographix_base_url: str = ""
    # airteltigo ussd configuration
    airtel_tigo_ussd_host: str = ""
    airtel_tigo_ussd_port: int = 2775
    # telecel ussd configuration
    telecel_ussd_host: str = ""
    telecel_ussd_port: int = 2775
    # mtn ussd configuration
    mtn_ussd_base_url: str = ""
    mtn_ussd_app_key: str = ""
    mtn_ussd_host: str = ""
    mtn_ussd_port: int = 443
    # Keycloak Server Configuration
    keycloak_client_id: str = ""
    keycloak_client_secret: str = ""
    keycloak_uri: str = ""
    keycloak_realm: str = ""
    jwt_algorithms: list = ["HS256", "RS256"]
    jwt_public_key: str = ""

    @property
    def SQLALCHEMY_DATABASE_URI(self):  # noqa
        return "postgresql+asyncpg://{db_user}:{password}@{host}:{port}/{db_name}".format(  # noqa
            db_user=self.db_user,
            host=self.db_host,
            password=self.db_password,
            port=self.db_port,
            db_name=self.db_name,
        )

    class Config:
        env_file = ".env"
        extra = "allow"


class DevelopmentConfig(BaseConfig):
    pass


class UatConfig(BaseConfig):
    at_callback_url: str = "https://ussd-uat.newgas.online/at"


class ProductionConfig(BaseConfig):
    at_callback_url: str = "https://ussd.newgas.online/at"


class TestingConfig(BaseConfig):
    test_db_host: str = ""
    test_db_user: str = ""
    test_db_password: str = ""
    test_db_name: str = ""
    test_db_port: str = ""
    db_ssl: bool = False

    @property
    def SQLALCHEMY_DATABASE_URI(self):  # noqa
        return "postgresql+asyncpg://{db_user}:{password}@{host}:{port}/{db_name}".format(  # noqa
            db_user=self.test_db_user,
            host=self.test_db_host,
            password=self.test_db_password,
            port=self.test_db_port,
            db_name=self.test_db_name,
        )


def get_settings():
    load_dotenv(".env")
    config_cls_dict = {
        constants.DEVELOPMENT_ENVIRONMENT: DevelopmentConfig,
        constants.UAT_ENVIRONMENT: UatConfig,
        constants.PRODUCTION_ENVIRONMENT: ProductionConfig,
        constants.TESTING_ENVIRONMENT: TestingConfig,
    }
    return config_cls_dict[os.getenv("APP_ENV")]()


settings = get_settings()
