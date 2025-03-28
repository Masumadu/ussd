import enum


class SortResultEnum(enum.Enum):
    """
    Enum values for performing sort on results
    """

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
