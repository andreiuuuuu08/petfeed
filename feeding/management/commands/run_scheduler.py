import logging
import time

from apscheduler.schedulers.background import BackgroundScheduler
from django.conf import settings
from django.core.management.base import BaseCommand

from devices.services_gpio import run_self_check
from feeding.services import execute_due_schedules

LOGGER = logging.getLogger("feeding.scheduler")


class Command(BaseCommand):
    help = "Runs the feeder schedule executor loop"

    def handle(self, *args, **options):
        check = run_self_check()
        if check.ok:
            LOGGER.info("hardware_self_check ok checks=%s", check.checks)
        else:
            LOGGER.error("hardware_self_check failed checks=%s", check.checks)

        scheduler = BackgroundScheduler(timezone=settings.TIME_ZONE)

        def run_tick():
            result = execute_due_schedules()
            LOGGER.info("scheduler_tick executed=%s skipped=%s", result["executed"], result["skipped"])
            self.stdout.write(f"tick executed={result['executed']} skipped={result['skipped']}")

        scheduler.add_job(
            run_tick,
            "interval",
            seconds=settings.SCHEDULER_TICK_SECONDS,
            id="feeding-tick",
            replace_existing=True,
        )
        scheduler.start()

        LOGGER.info("scheduler_started tick_seconds=%s", settings.SCHEDULER_TICK_SECONDS)
        self.stdout.write(self.style.SUCCESS("Scheduler started"))
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            LOGGER.info("scheduler_stopping")
            self.stdout.write("Stopping scheduler")
            scheduler.shutdown(wait=False)
