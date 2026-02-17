from __future__ import annotations

from django.core.exceptions import ValidationError
from django.test import TestCase

from devices.models import Device
from devices.services_gpio import run_self_check


class DeviceModelTests(TestCase):
    def test_device_singleton_validation(self):
        Device.get_solo()
        second = Device(name="Second")
        with self.assertRaises(ValidationError):
            second.full_clean()

    def test_run_self_check_ok(self):
        result = run_self_check()
        self.assertTrue(result.ok)
        self.assertTrue(result.checks["device_exists"])
