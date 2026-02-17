#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _maybe_reexec_with_project_venv() -> None:
    if os.environ.get("PETFEED_SKIP_VENV_REEXEC") == "1":
        return

    project_root = Path(__file__).resolve().parent
    candidates = [
        project_root.parent / "venv" / "Scripts" / "python.exe",  # Windows
        project_root.parent / "venv" / "bin" / "python",  # Linux/macOS
    ]

    current = str(Path(sys.executable).resolve()).lower()
    for candidate in candidates:
        if not candidate.exists():
            continue
        target = str(candidate.resolve()).lower()
        if current == target:
            return

        os.environ["PETFEED_SKIP_VENV_REEXEC"] = "1"
        os.execv(str(candidate), [str(candidate), __file__, *sys.argv[1:]])


def main():
    """Run administrative tasks."""
    _maybe_reexec_with_project_venv()
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
