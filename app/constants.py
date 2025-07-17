import enum

APPLICATION_NAME = "NewGas Ussd Application"
TESTING_ENVIRONMENT = "testing"
PRODUCTION_ENVIRONMENT = "production"
DEVELOPMENT_ENVIRONMENT = "development"
UAT_ENVIRONMENT = "uat"
ENV_ERROR = "invalid environment: {}"
LOG_HEADER = f"{APPLICATION_NAME} Log"

MENU_PER_PROMPT = 5
SESSION_EXPIRATION = 60 * 10
PRODUCT_TYPES = ["steel", "composite"]
CUSTOMER_CARE = "0302428877"
CUSTOMER_CARE_HOURS = "(Mon-Fri: 8AM-5PM, Sat: 8AM-3PM)"
MTN_CHARACTER_LIMIT = 135
TELECEL_CHARACTER_LIMIT = 135
AIRTELTIGO_CHARACTER_LIMIT = 135


class SortResultEnum(enum.Enum):
    asc = "asc"
    desc = "desc"


class UssdProviderEnum(enum.Enum):
    mtn = "mtn"
    airtel_tigo = "airtel_tigo"
    telecel = "telecel"


class RegularExpressionEnum(enum.Enum):
    phone_number = r"(((02)[034567]|(05)[0345679])\d{7}$)|((\+?233)((2)[034567]|(5)[0345679])\d{7}$)"  # noqa
    pin = r"([0-9]{4}$)"
    gp_address = r"^[A-Za-z][A-Za-z0-9-\s]*$"
    name = r"^[A-Za-z\s]+$"


class OrderTypeEnum(enum.Enum):
    new = "new"
    previous = "previous"
    refill = "refill"
