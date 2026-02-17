from __future__ import annotations

import logging

from django.db.backends.signals import connection_created
from django.dispatch import receiver

LOGGER = logging.getLogger(__name__)


@receiver(connection_created)
def configure_sqlite(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return

    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=30000;")

    LOGGER.debug("SQLite connection configured with WAL and busy timeout")
