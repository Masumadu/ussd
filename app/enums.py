import enum


class SortResultEnum(enum.Enum):
    """
    Enum values for performing sort on results
    """

    asc = "asc"
    desc = "desc"


class TelcoEnum(enum.Enum):
    """
    Enum values for performing sort on results
    """

    africa_talking = "africa_talking"
    mtn = "mtn"
    airtel_tigo = "airtel_tigo"
    telecel = "telecel"
