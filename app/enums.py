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
