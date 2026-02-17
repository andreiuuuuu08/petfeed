from __future__ import annotations

import datetime as dt
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Creates a SQLite backup and prunes old backups"

    def handle(self, *args, **options):
        backups_dir = Path(settings.BASE_DIR) / "backups"
        backups_dir.mkdir(exist_ok=True)

        timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        target_path = backups_dir / f"petfeed-{timestamp}.sqlite3"

        source_conn = connection.connection
        if source_conn is None:
            connection.ensure_connection()
            source_conn = connection.connection

        import sqlite3

        with sqlite3.connect(target_path) as target_conn:
            source_conn.backup(target_conn)

        retention_days = settings.BACKUP_RETENTION_DAYS
        cutoff = dt.datetime.now() - dt.timedelta(days=retention_days)

        removed = 0
        for file in backups_dir.glob("petfeed-*.sqlite3"):
            if dt.datetime.fromtimestamp(file.stat().st_mtime) < cutoff:
                file.unlink(missing_ok=True)
                removed += 1

        self.stdout.write(self.style.SUCCESS(f"Backup created: {target_path}"))
        self.stdout.write(f"Old backups removed: {removed}")
