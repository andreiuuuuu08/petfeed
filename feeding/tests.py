from __future__ import annotations

import datetime as dt
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.utils import timezone

from alerts.models import Alert
from devices.models import Device
from devices.services_gpio import set_enabled
from feeding.models import FeedingSchedule
from feeding.services import dispatch_feed, execute_due_schedules
from pets.models import Pet


class FeedingTests(TestCase):
    def setUp(self):
        self.pet = Pet.objects.create(
            name="Milo",
            pet_type=Pet.TYPE_CAT,
            age_years=3,
            weight_kg=4.2,
            is_active=True,
        )

    def test_schedule_unique_active_constraint(self):
        FeedingSchedule.objects.create(pet=self.pet, time_of_day=dt.time(8, 0), grams=20, is_active=True)
        with self.assertRaises(IntegrityError):
            FeedingSchedule.objects.create(pet=self.pet, time_of_day=dt.time(8, 0), grams=30, is_active=True)

    def test_dispatch_blocked_when_device_disabled(self):
        set_enabled(False)
        result = dispatch_feed(pet=self.pet, grams=5, source="manual")
        self.assertFalse(result.success)
        self.assertEqual(result.result, "blocked")
        self.assertEqual(Alert.objects.filter(type="missed_feeding").count(), 1)

    def test_scheduler_executes_due_once(self):
        set_enabled(True)
        now = timezone.localtime().replace(second=0, microsecond=0)
        FeedingSchedule.objects.create(
            pet=self.pet,
            time_of_day=dt.time(now.hour, now.minute),
            grams=8,
            is_active=True,
        )

        first = execute_due_schedules(now=now)
        second = execute_due_schedules(now=now)

        self.assertEqual(first["executed"], 1)
        self.assertEqual(second["executed"], 0)


class BackupCommandTests(TestCase):
    @override_settings(BACKUP_RETENTION_DAYS=1)
    def test_backup_command_creates_file_and_prunes_old(self):
        backups_dir = Path(settings.BASE_DIR) / "backups"
        backups_dir.mkdir(exist_ok=True)

        old_file = backups_dir / "petfeed-old.sqlite3"
        old_file.write_text("old", encoding="utf-8")
        old_time = timezone.now() - dt.timedelta(days=3)
        old_ts = old_time.timestamp()
        import os

        os.utime(old_file, (old_ts, old_ts))

        call_command("backup_sqlite")

        new_files = list(backups_dir.glob("petfeed-*.sqlite3"))
        self.assertGreaterEqual(len(new_files), 1)
        self.assertFalse(old_file.exists())
