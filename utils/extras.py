def create_user_key(user_id: str, flag: str = None):
    if flag:
        from hashlib import sha256

        return sha256(user_id.encode("utf-8")).hexdigest()
    return user_id if user_id.startswith("user") else f"user:{user_id}"


from database.models import (
    Sales,
    Catalog,
    Inventory,
    Creditors,
    Credited,
    OperationExpenses,
)

MODELS = [
    Sales,
    Catalog,
    Inventory,
    Creditors,
    Credited,
    OperationExpenses,
]

from re import compile

# Regex pattern to match datetime.datetime(year, month, day, hour, minute, second, microsecond)
DATETIME_REGEX = compile(
    r"datetime\.datetime\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*(\d+))?(?:\s*,\s*(\d+))?(?:\s*,\s*(\d+))?(?:\s*,\s*(\d+))?\s*\)"
)


def _replacer(match):
    """Converts a matched datetime.datetime tuple string into a standard ISO-8601 string."""
    groups = match.groups()
    # Extract structural arguments, defaulting missing time components to 0
    year, month, day = int(groups[0]), int(groups[1]), int(groups[2])
    hour = int(groups[3]) if groups[3] is not None else 0
    minute = int(groups[4]) if groups[4] is not None else 0
    second = int(groups[5]) if groups[5] is not None else 0
    microsecond = int(groups[6]) if groups[6] is not None else 0

    from datetime import datetime

    dt = datetime(year, month, day, hour, minute, second, microsecond)
    # Return as a valid JSON string literal
    return f'"{dt.isoformat()}"'


def decode_json_objects(data: str):
    if not isinstance(data, str):
        return data

    from json import loads, JSONDecodeError
    from ast import literal_eval

    cleaned_data = DATETIME_REGEX.sub(_replacer, data)
    try:
        return loads(cleaned_data)
    except JSONDecodeError:
        # Fallback to ast.literal_eval if it contains other python-specific structures
        try:
            return literal_eval(cleaned_data)
        except Exception:
            # If everything fails, return the cleaned raw string or raise
            return cleaned_data
            # raise ValueError(f"Failed to parse cleaned data payload: {cleaned_data}")


def clean_str(data: Any):
    return data.lower().strip() if isinstance(data, str) else data


def clean_data(
    data: dict, flag: str = None, flags: list = ["token", "password", "otp"]
):
    for k in data.copy().keys():
        if clean_str(k) in flags:
            if not flag or flags.index(k) > 1:
                del data[k]
        elif not k.islower():
            if isinstance(data[k], str) and data[k].isalpha():
                data[clean_str(k)] = clean_str(data[k])
            else:
                data[clean_str(k)] = data[k]
            del data[k]
    return data


db_keys = {"POSTGRES_USER", "POSTGRES_PASSWORD", "DB_HOST", "DB_URL"}
TS_FLAGS = ("create", "update")


from functools import wraps, partial
from asyncio import get_running_loop
from inspect import iscoroutinefunction
from typing import Callable, Any


def run_in_thread_pool(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator that converts sync funcs to async funcs to avoid blocking"""

    @wraps(func)
    async def wrapper(*args: Any, **kwargs: Any):
        if iscoroutinefunction(func):
            return await func(*args, **kwargs)
        loop = get_running_loop()
        return await loop.run_in_executor(None, partial(func, *args, **kwargs))

    return wrapper
