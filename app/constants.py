APPLICATION_NAME = "NewGas Ussd Application"
TESTING_ENVIRONMENT = "testing"
PRODUCTION_ENVIRONMENT = "production"
DEVELOPMENT_ENVIRONMENT = "development"
UAT_ENVIRONMENT = "uat"
ENV_ERROR = "invalid environment: {}"
LOG_HEADER = f"{APPLICATION_NAME} Log"

MENU_PER_PROMPT = 5

ORDER_TYPE = {
    "new": "cash_deposit",
    "exchange": "cylinder_deposit",
    "refill": "refill",
}
