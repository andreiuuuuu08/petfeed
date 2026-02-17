from __future__ import annotations

import time
from functools import wraps
from typing import Any, Callable, TypeVar

from django.db import OperationalError

F = TypeVar("F", bound=Callable[..., Any])


LOCK_TOKENS = ("database is locked", "database table is locked")


def with_sqlite_retry(retries: int = 5, delay: float = 0.25) -> Callable[[F], F]:
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any):
            attempts = 0
            while True:
                try:
                    return func(*args, **kwargs)
                except OperationalError as exc:
                    message = str(exc).lower()
                    attempts += 1
                    if attempts > retries or not any(token in message for token in LOCK_TOKENS):
                        raise
                    time.sleep(delay * attempts)

        return wrapper  # type: ignore[return-value]

    return decorator
