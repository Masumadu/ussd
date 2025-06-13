import re

from app.constants import RegularExpressionEnum
from app.core.exceptions import AppException


def remove_none_fields(data: dict):
    data = {key: value for key, value in data.items() if value not in ["", None]}
    return data


def validate_phone(phone_number: str):
    # reminder: split regex into local and international format
    split_regex = RegularExpressionEnum.phone_number.value.split("|")
    # reminder: check if phone number is in local format
    local_format = re.fullmatch("|".join(split_regex[:2]), phone_number)
    # reminder: check if phone number is in international format
    international_format = re.fullmatch("|".join(split_regex[2:]), phone_number)
    if not local_format and not international_format:
        raise AppException.ValidationException("invalid phone number format")
    international = re.sub(r"(^0)|(^\+233)", "233", phone_number)
    local = re.sub(r"^\+?233", "0", phone_number)
    return local, international
