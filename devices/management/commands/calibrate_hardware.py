from django.core.management.base import BaseCommand

from devices.services_gpio import run_self_check


class Command(BaseCommand):
    help = "Runs hardware self-check and prints calibration guidance"

    def handle(self, *args, **options):
        result = run_self_check()
        self.stdout.write(self.style.SUCCESS(result.message) if result.ok else self.style.ERROR(result.message))

        for key, value in result.checks.items():
            marker = "OK" if value else "FAIL"
            self.stdout.write(f"[{marker}] {key}")

        self.stdout.write("\nCalibration checklist:")
        self.stdout.write("1. Tare HX711 with empty platform")
        self.stdout.write("2. Measure known weights to compute scale")
        self.stdout.write("3. Measure full/empty ultrasonic distances")
        self.stdout.write("4. Validate grams-per-step on 3 repeated trials")
