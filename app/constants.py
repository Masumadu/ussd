APPLICATION_NAME = "NewGas Ussd Application"
TESTING_ENVIRONMENT = "testing"
PRODUCTION_ENVIRONMENT = "production"
DEVELOPMENT_ENVIRONMENT = "development"
UAT = "uat"
ENV_ERROR = "invalid environment: {}"
LOG_HEADER = f"{APPLICATION_NAME}_log"


ORDER_TYPE = {
    "new": "cash_deposit",
    "exchange": "cylinder_deposit",
    "refill": "refill",
}
