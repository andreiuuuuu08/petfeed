# PetFeed

AI Pet Feeding System (Django + SQLite + Raspberry Pi 3B)

## One-Command Bootstrap
From `petfeed/` run:

```powershell
.\setup.ps1 -SuperUserName admin -SuperUserEmail admin@example.com -SuperUserPassword "Admin123!"
```

Optional first-time dependency install:

```powershell
.\setup.ps1 -InstallDeps -SuperUserPassword "Admin123!"
```

This script will:
1. Create `.env` from `.env.example` if missing.
2. Run migrations.
3. Create superuser if not already present.
4. Start web server and scheduler in separate PowerShell windows.

## Manual Quick Start
1. `cd c:\aipetfeedsys`
2. `venv\Scripts\activate`
3. `cd petfeed`
4. `copy .env.example .env`
5. `python manage.py migrate`
6. `python manage.py createsuperuser`
7. `python manage.py runserver 0.0.0.0:8000`
8. In another terminal: `python manage.py run_scheduler`

## Real Hardware Mode
Set `HARDWARE_SIMULATION=0` in `.env` when running on Raspberry Pi.

## AI Provider (Google Gemini Flash 3)
Add these entries to `.env`:

```powershell
GEMINI_API_KEY=your_google_ai_key_here
GEMINI_MODEL=gemini-3-flash
GEMINI_TIMEOUT_SEC=20
```

`generate_recommendation` now attempts Google Gemini Flash 3 first and falls back to local rule/ML logic when Gemini is unavailable.

GPIO integration is implemented in `devices/services_gpio.py` for:
- IR sensor
- HC-SR04 ultrasonic level sensing
- HX711 load-cell reads
- ULN2003 stepper motor control
- LED/buzzer feedback

Important wiring constraints:
- Use regulated external 5V for ULN2003 + stepper motor.
- Tie external supply GND to Raspberry Pi GND.
- Use voltage divider on HC-SR04 ECHO before Pi GPIO input.

## Routes
- `/dashboard`
- `/pets`
- `/schedules`
- `/logs`
- `/alerts`
- `/settings/calibration`
- `/healthz`

## JSON APIs
- `GET /api/device/status`
- `POST /api/device/toggle`
- `POST /api/feed/dispense`
- `POST /api/schedules`
- `POST /api/recommendations/generate`
- `POST /api/recommendations/adopt`
- `GET /api/alerts`

## Management Commands
- `python manage.py run_scheduler`
- `python manage.py backup_sqlite`
- `python manage.py calibrate_hardware`

## Systemd templates
See files in `deploy/` for web, scheduler, and backup services.
