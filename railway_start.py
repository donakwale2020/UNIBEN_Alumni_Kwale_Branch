"""Railway startup entry point with safe numeric PORT handling."""
import os
import subprocess
import sys


def main():
    raw_port = os.environ.get("PORT", "8000").strip()
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise SystemExit(
            f"Invalid Railway PORT value {raw_port!r}. PORT must be a numeric TCP port."
        )
    if not 1 <= port <= 65535:
        raise SystemExit(f"Invalid Railway PORT value {port}. Expected 1-65535.")

    management_commands = [
        [sys.executable, "manage.py", "migrate", "--fake-initial", "--noinput"],
        [sys.executable, "manage.py", "ensure_member_registration_schema"],
        [sys.executable, "manage.py", "ensure_admin_group"],
        [sys.executable, "manage.py", "ensure_site_settings_schema"],
        [sys.executable, "manage.py", "ensure_thrift_schema"],
    ]
    for command in management_commands:
        print("Running:", " ".join(command), flush=True)
        subprocess.run(command, check=True)

    # Pass the numeric port as an argument; never hand the literal "$PORT"
    # token to Gunicorn. exec also lets Gunicorn receive Railway signals.
    os.execvp(
        "gunicorn",
        ["gunicorn", "config.wsgi:application", "--bind", f"0.0.0.0:{port}"],
    )


if __name__ == "__main__":
    main()
