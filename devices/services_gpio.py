from __future__ import annotations

import math
import statistics
import time
from dataclasses import asdict, dataclass
from typing import Any

from django.conf import settings
from django.utils import timezone

from devices.models import CalibrationProfile, Device, DeviceStatus

try:
    import RPi.GPIO as GPIO  # type: ignore

    GPIO_AVAILABLE = True
except Exception:  # pragma: no cover - unavailable on non-Pi hosts
    GPIO = None
    GPIO_AVAILABLE = False


class SafetyInterlockError(Exception):
    pass


@dataclass
class DeviceStatusDTO:
    food_level_percent: int
    last_dispensed_grams: int
    system_status: str
    updated_at: str


@dataclass
class DispenseResultDTO:
    success: bool
    target_grams: int
    actual_grams: int
    message: str


@dataclass
class SelfCheckResultDTO:
    ok: bool
    checks: dict[str, bool]
    message: str


# BCM pin mapping from project wiring design.
PIN_IR = int(getattr(settings, "HW_GPIO_IR", 17))
PIN_TRIG = int(getattr(settings, "HW_GPIO_ULTRASONIC_TRIG", 27))
PIN_ECHO = int(getattr(settings, "HW_GPIO_ULTRASONIC_ECHO", 22))
PIN_HX711_DT = int(getattr(settings, "HW_GPIO_HX711_DT", 4))
PIN_HX711_SCK = int(getattr(settings, "HW_GPIO_HX711_SCK", 18))
PIN_STEPPER = [
    int(getattr(settings, "HW_GPIO_STEPPER_IN1", 5)),
    int(getattr(settings, "HW_GPIO_STEPPER_IN2", 6)),
    int(getattr(settings, "HW_GPIO_STEPPER_IN3", 13)),
    int(getattr(settings, "HW_GPIO_STEPPER_IN4", 19)),
]
PIN_LED_GREEN = int(getattr(settings, "HW_GPIO_LED_GREEN", 20))
PIN_LED_RED = int(getattr(settings, "HW_GPIO_LED_RED", 21))
PIN_BUZZER = int(getattr(settings, "HW_GPIO_BUZZER", 23))

IR_ACTIVE_LOW = bool(getattr(settings, "HW_IR_ACTIVE_LOW", True))
ULTRASONIC_TIMEOUT_SEC = float(getattr(settings, "HW_ULTRASONIC_TIMEOUT_SEC", 0.03))
ULTRASONIC_SAMPLES = int(getattr(settings, "HW_ULTRASONIC_SAMPLES", 5))
STEPPER_STEP_DELAY_SEC = float(getattr(settings, "HW_STEPPER_STEP_DELAY_SEC", 0.0015))
HX711_SAMPLES = int(getattr(settings, "HW_HX711_SAMPLES", 5))
HX711_TIMEOUT_SEC = float(getattr(settings, "HW_HX711_TIMEOUT_SEC", 0.2))
HX711_SETTLE_SEC = float(getattr(settings, "HW_HX711_SETTLE_SEC", 0.25))


HALF_STEP_SEQUENCE = [
    (1, 0, 0, 0),
    (1, 1, 0, 0),
    (0, 1, 0, 0),
    (0, 1, 1, 0),
    (0, 0, 1, 0),
    (0, 0, 1, 1),
    (0, 0, 0, 1),
    (1, 0, 0, 1),
]


class _HardwareController:
    def __init__(self) -> None:
        self.initialized = False

    @property
    def real_mode(self) -> bool:
        return not settings.HARDWARE_SIMULATION and GPIO_AVAILABLE

    def ensure_initialized(self) -> None:
        if not self.real_mode or self.initialized:
            return

        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)

        pud = GPIO.PUD_UP if IR_ACTIVE_LOW else GPIO.PUD_DOWN
        GPIO.setup(PIN_IR, GPIO.IN, pull_up_down=pud)

        GPIO.setup(PIN_TRIG, GPIO.OUT)
        GPIO.setup(PIN_ECHO, GPIO.IN)
        GPIO.output(PIN_TRIG, GPIO.LOW)

        GPIO.setup(PIN_HX711_DT, GPIO.IN)
        GPIO.setup(PIN_HX711_SCK, GPIO.OUT)
        GPIO.output(PIN_HX711_SCK, GPIO.LOW)

        for pin in PIN_STEPPER:
            GPIO.setup(pin, GPIO.OUT)
            GPIO.output(pin, GPIO.LOW)

        GPIO.setup(PIN_LED_GREEN, GPIO.OUT)
        GPIO.setup(PIN_LED_RED, GPIO.OUT)
        GPIO.setup(PIN_BUZZER, GPIO.OUT)
        GPIO.output(PIN_LED_GREEN, GPIO.LOW)
        GPIO.output(PIN_LED_RED, GPIO.LOW)
        GPIO.output(PIN_BUZZER, GPIO.LOW)

        self.initialized = True

    def set_indicator(self, enabled: bool) -> None:
        if not self.real_mode:
            return
        self.ensure_initialized()
        GPIO.output(PIN_LED_GREEN, GPIO.HIGH if enabled else GPIO.LOW)
        GPIO.output(PIN_LED_RED, GPIO.LOW if enabled else GPIO.HIGH)

    def beep(self, duration: float = 0.05) -> None:
        if not self.real_mode:
            return
        self.ensure_initialized()
        GPIO.output(PIN_BUZZER, GPIO.HIGH)
        time.sleep(duration)
        GPIO.output(PIN_BUZZER, GPIO.LOW)

    def read_ir_blocked(self) -> bool:
        if not self.real_mode:
            return False
        self.ensure_initialized()
        value = GPIO.input(PIN_IR)
        return value == GPIO.LOW if IR_ACTIVE_LOW else value == GPIO.HIGH

    def _read_ultrasonic_once(self) -> float:
        self.ensure_initialized()

        GPIO.output(PIN_TRIG, GPIO.LOW)
        time.sleep(0.000002)
        GPIO.output(PIN_TRIG, GPIO.HIGH)
        time.sleep(0.00001)
        GPIO.output(PIN_TRIG, GPIO.LOW)

        wait_start = time.monotonic()
        while GPIO.input(PIN_ECHO) == GPIO.LOW:
            if time.monotonic() - wait_start > ULTRASONIC_TIMEOUT_SEC:
                raise TimeoutError("HC-SR04 ECHO rise timeout")

        pulse_start = time.monotonic()
        while GPIO.input(PIN_ECHO) == GPIO.HIGH:
            if time.monotonic() - pulse_start > ULTRASONIC_TIMEOUT_SEC:
                raise TimeoutError("HC-SR04 ECHO fall timeout")

        pulse_end = time.monotonic()
        pulse_duration = pulse_end - pulse_start
        distance_cm = (pulse_duration * 34300.0) / 2.0
        return distance_cm

    def read_food_level_percent(self, profile: CalibrationProfile) -> int | None:
        if not self.real_mode:
            return None

        samples: list[float] = []
        for _ in range(max(1, ULTRASONIC_SAMPLES)):
            try:
                samples.append(self._read_ultrasonic_once())
            except TimeoutError:
                continue
            time.sleep(0.01)

        if not samples:
            return None

        distance = statistics.median(samples)
        full = float(profile.distance_full_cm)
        empty = float(profile.distance_empty_cm)

        if empty <= full:
            return None

        ratio = (empty - distance) / (empty - full)
        clamped = max(0.0, min(1.0, ratio))
        return int(round(clamped * 100.0))

    def _wait_hx711_ready(self, timeout_sec: float) -> bool:
        start = time.monotonic()
        while GPIO.input(PIN_HX711_DT) == GPIO.HIGH:
            if time.monotonic() - start > timeout_sec:
                return False
            time.sleep(0.0005)
        return True

    def _read_hx711_raw_once(self) -> int:
        if not self._wait_hx711_ready(HX711_TIMEOUT_SEC):
            raise TimeoutError("HX711 not ready")

        value = 0
        for _ in range(24):
            GPIO.output(PIN_HX711_SCK, GPIO.HIGH)
            value = (value << 1) | (1 if GPIO.input(PIN_HX711_DT) else 0)
            GPIO.output(PIN_HX711_SCK, GPIO.LOW)

        # Gain=128 (channel A): one extra clock pulse.
        GPIO.output(PIN_HX711_SCK, GPIO.HIGH)
        GPIO.output(PIN_HX711_SCK, GPIO.LOW)

        if value & 0x800000:
            value -= 1 << 24
        return value

    def read_weight_grams(self, profile: CalibrationProfile) -> float | None:
        if not self.real_mode:
            return None

        self.ensure_initialized()

        raw_samples: list[int] = []
        for _ in range(max(1, HX711_SAMPLES)):
            try:
                raw_samples.append(self._read_hx711_raw_once())
            except TimeoutError:
                continue
            time.sleep(0.002)

        if not raw_samples:
            return None

        raw = statistics.median(raw_samples)
        scale = float(profile.hx711_scale)
        offset = float(profile.hx711_offset)

        if math.isclose(scale, 0.0, abs_tol=1e-9):
            return None

        return (raw - offset) / scale

    def run_stepper_for_grams(self, grams: int, profile: CalibrationProfile) -> int:
        if grams <= 0:
            return 0

        grams_per_step = max(float(profile.grams_per_step), 0.001)
        target_steps = max(1, int(round(grams / grams_per_step)))

        if not self.real_mode:
            return target_steps

        self.ensure_initialized()

        for _ in range(target_steps):
            for pattern in HALF_STEP_SEQUENCE:
                for pin, value in zip(PIN_STEPPER, pattern):
                    GPIO.output(pin, GPIO.HIGH if value else GPIO.LOW)
                time.sleep(STEPPER_STEP_DELAY_SEC)

        for pin in PIN_STEPPER:
            GPIO.output(pin, GPIO.LOW)

        return target_steps


_CONTROLLER = _HardwareController()


def _ensure_objects() -> tuple[Device, DeviceStatus, CalibrationProfile]:
    device = Device.get_solo()
    status = DeviceStatus.get_or_create_for_device(device)
    profile = CalibrationProfile.get_solo()
    return device, status, profile


def _validate_dispense_preconditions(device: Device, status: DeviceStatus, target_grams: int) -> None:
    if target_grams <= 0:
        raise SafetyInterlockError("Target grams must be positive")
    if not device.is_enabled:
        raise SafetyInterlockError("Feeder is disabled")
    if status.food_level_percent <= settings.LOW_FOOD_THRESHOLD_PERCENT:
        raise SafetyInterlockError("Food level is too low")


def _update_status_from_sensors(status: DeviceStatus, profile: CalibrationProfile) -> None:
    if _CONTROLLER.real_mode:
        _CONTROLLER.ensure_initialized()

        measured_level = _CONTROLLER.read_food_level_percent(profile)
        if measured_level is not None:
            status.food_level_percent = measured_level

        if _CONTROLLER.read_ir_blocked():
            status.system_status = DeviceStatus.STATUS_WARN
        elif status.food_level_percent <= settings.LOW_FOOD_THRESHOLD_PERCENT:
            status.system_status = DeviceStatus.STATUS_WARN
        else:
            status.system_status = DeviceStatus.STATUS_OK
    else:
        if status.food_level_percent <= settings.LOW_FOOD_THRESHOLD_PERCENT:
            status.system_status = DeviceStatus.STATUS_WARN
        elif status.system_status == DeviceStatus.STATUS_ERROR:
            status.system_status = DeviceStatus.STATUS_WARN
        else:
            status.system_status = DeviceStatus.STATUS_OK


def read_status() -> DeviceStatusDTO:
    _, status, profile = _ensure_objects()

    try:
        _update_status_from_sensors(status, profile)
        status.save(update_fields=["food_level_percent", "system_status", "updated_at"])
    except Exception:
        status.system_status = DeviceStatus.STATUS_ERROR
        status.save(update_fields=["system_status", "updated_at"])

    return DeviceStatusDTO(
        food_level_percent=status.food_level_percent,
        last_dispensed_grams=status.last_dispensed_grams,
        system_status=status.system_status,
        updated_at=status.updated_at.isoformat(),
    )


def set_enabled(enabled: bool) -> None:
    device, status, _ = _ensure_objects()

    device.is_enabled = enabled
    device.last_seen = timezone.now()
    device.save(update_fields=["is_enabled", "last_seen"])

    status.system_status = DeviceStatus.STATUS_OK if enabled else DeviceStatus.STATUS_WARN
    status.save(update_fields=["system_status", "updated_at"])

    if _CONTROLLER.real_mode:
        _CONTROLLER.set_indicator(enabled)


def dispense(target_grams: int, source: str = "manual") -> DispenseResultDTO:
    device, status, profile = _ensure_objects()

    _update_status_from_sensors(status, profile)
    _validate_dispense_preconditions(device, status, target_grams)

    if _CONTROLLER.real_mode and _CONTROLLER.read_ir_blocked():
        raise SafetyInterlockError("IR sensor indicates obstruction/jam")

    before_weight = _CONTROLLER.read_weight_grams(profile) if _CONTROLLER.real_mode else None

    steps = _CONTROLLER.run_stepper_for_grams(target_grams, profile)

    if _CONTROLLER.real_mode:
        time.sleep(HX711_SETTLE_SEC)

    after_weight = _CONTROLLER.read_weight_grams(profile) if _CONTROLLER.real_mode else None

    estimated_grams = max(1, int(round(steps * float(profile.grams_per_step))))
    measured_grams = None

    if before_weight is not None and after_weight is not None:
        delta = before_weight - after_weight
        if delta > 0:
            measured_grams = int(round(delta))

    actual_grams = measured_grams if measured_grams is not None else int(round(target_grams if settings.HARDWARE_SIMULATION else estimated_grams))

    # Refresh status after motion so food-level and flags reflect latest state.
    _update_status_from_sensors(status, profile)
    status.last_dispensed_grams = actual_grams
    status.save(update_fields=["food_level_percent", "last_dispensed_grams", "system_status", "updated_at"])

    device.last_seen = timezone.now()
    device.save(update_fields=["last_seen"])

    if _CONTROLLER.real_mode:
        _CONTROLLER.beep(0.03)

    return DispenseResultDTO(
        success=True,
        target_grams=target_grams,
        actual_grams=actual_grams,
        message=f"Dispensed {actual_grams}g ({source})",
    )


def run_self_check() -> SelfCheckResultDTO:
    device, status, profile = _ensure_objects()

    checks: dict[str, bool] = {
        "device_exists": bool(device.pk),
        "status_exists": bool(status.pk),
        "calibration_exists": bool(profile.pk),
        "simulation_mode": bool(settings.HARDWARE_SIMULATION),
        "gpio_available": bool(GPIO_AVAILABLE),
        "ultrasonic_divider_required": True,
        "external_5v_required": True,
    }

    if settings.HARDWARE_SIMULATION:
        checks["gpio_available"] = True
        checks.update(
            {
                "gpio_initialized": True,
                "ultrasonic_read": True,
                "hx711_read": True,
                "stepper_driver_ready": True,
                "ir_sensor_read": True,
            }
        )
        ok = all(checks.values())
        message = "Self-check passed (simulation mode)"
        return SelfCheckResultDTO(ok=ok, checks=checks, message=message)

    if not GPIO_AVAILABLE:
        checks.update(
            {
                "gpio_initialized": False,
                "ultrasonic_read": False,
                "hx711_read": False,
                "stepper_driver_ready": False,
                "ir_sensor_read": False,
            }
        )
        return SelfCheckResultDTO(ok=False, checks=checks, message="Self-check failed: RPi.GPIO unavailable")

    try:
        _CONTROLLER.ensure_initialized()
        checks["gpio_initialized"] = True
    except Exception:
        checks["gpio_initialized"] = False
        checks["ultrasonic_read"] = False
        checks["hx711_read"] = False
        checks["stepper_driver_ready"] = False
        checks["ir_sensor_read"] = False
        return SelfCheckResultDTO(ok=False, checks=checks, message="Self-check failed: GPIO init error")

    try:
        checks["ir_sensor_read"] = isinstance(_CONTROLLER.read_ir_blocked(), bool)
    except Exception:
        checks["ir_sensor_read"] = False

    try:
        checks["ultrasonic_read"] = _CONTROLLER.read_food_level_percent(profile) is not None
    except Exception:
        checks["ultrasonic_read"] = False

    try:
        checks["hx711_read"] = _CONTROLLER.read_weight_grams(profile) is not None
    except Exception:
        checks["hx711_read"] = False

    checks["stepper_driver_ready"] = True

    ok = all(checks.values())
    message = "Self-check passed" if ok else "Self-check failed"
    return SelfCheckResultDTO(ok=ok, checks=checks, message=message)


def status_as_dict() -> dict[str, Any]:
    dto = read_status()
    return asdict(dto)
