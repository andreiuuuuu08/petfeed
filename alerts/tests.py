from django.test import TestCase

from alerts.services import create_alert


class AlertServiceTests(TestCase):
    def test_create_alert_in_app(self):
        alert = create_alert(alert_type="sensor_error", severity="high", message="sensor timeout", send_channels=False)
        self.assertEqual(alert.channel_status_json["in_app"], "stored")
        self.assertEqual(alert.severity, "high")
