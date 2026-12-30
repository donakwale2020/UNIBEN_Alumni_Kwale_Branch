"""
Interactive local MariaDB/MySQL setup for the UNIBEN Alumni Kwale portal.
Prompts for connection parameters, tests authentication, creates the database
if the supplied account has permission, and writes the settings to .env.
"""
from getpass import getpass
from pathlib import Path
import os
import re
import sys

import pymysql
from pymysql.err import OperationalError, ProgrammingError

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"

def read_existing():
    values = {}
    if ENV_FILE.exists():
        for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values

def ask(label, default):
    value = input(f"{label} [{default}]: ").strip()
    return value or str(default)

def main():
    old = read_existing()
    print("\nUNIBEN ALUMNI KWALE BRANCH – DATABASE CONNECTION SETUP")
    print("Enter the details for your LOCAL MariaDB/MySQL server.")
    print("The password is hidden while you type. Press Enter to retain an existing value where offered.\n")

    host = ask("Database host", old.get("DB_HOST", "127.0.0.1"))
    port_text = ask("Database port", old.get("DB_PORT", "3307"))
    # Use the established project database; do not silently create or migrate
    # a similarly named empty database.
    db_name = "uniben_alumni_kwale"
    print(f"Database name fixed for this project: {db_name}")
    db_user = ask("Database username", old.get("DB_USER", "root"))
    previous_password = old.get("DB_PASSWORD", "")
    if previous_password:
        keep = input("Keep the saved database password? [Y/n]: ").strip().lower()
        password = previous_password if keep in ("", "y", "yes") else getpass("Enter database password: ")
    else:
        password = getpass("Enter database password (press Enter if none): ")

    try:
        port = int(port_text)
        if not (1 <= port <= 65535):
            raise ValueError
    except ValueError:
        print("ERROR: Port must be a number between 1 and 65535.")
        return 2

    if not re.fullmatch(r"[A-Za-z0-9_]+", db_name):
        print("ERROR: Use only letters, numbers and underscores in the database name.")
        return 2

    print("\nTesting connection to database server...")
    try:
        connection = pymysql.connect(
            host=host, port=port, user=db_user, password=password,
            charset="utf8mb4", connect_timeout=8, autocommit=True
        )
    except OperationalError as exc:
        code = exc.args[0] if exc.args else "unknown"
        print(f"\nDATABASE CONNECTION FAILED ({code}): {exc}")
        if code == 1045:
            print("Access denied: the username/password or permitted host is incorrect.")
            print("Check the MariaDB account password, username and host privileges.")
            print("If root has no password, press Enter at the password prompt.")
        elif code in (2003, 2002):
            print("MariaDB is not reachable. Confirm the service is running and the port is correct.")
            print("Your local MariaDB may use port 3307 rather than 3306.")
        print("\nNo migrations were run. Correct the connection details and run build.bat again.")
        return 2
    except Exception as exc:
        print(f"\nDATABASE CONNECTION FAILED: {exc}")
        print("No migrations were run.")
        return 2

    try:
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            cursor.execute("SELECT VERSION()")
            version = cursor.fetchone()[0]
        connection.close()
    except (OperationalError, ProgrammingError) as exc:
        connection.close()
        print(f"\nConnected to MariaDB, but could not create/check database '{db_name}': {exc}")
        print("Create the database manually or use an account with CREATE DATABASE permission.")
        return 2

    # Preserve other environment values (Paystack, email, Railway settings, etc.)
    old.update({
        "DEBUG": old.get("DEBUG", "True"),
        "SECRET_KEY": old.get("SECRET_KEY", "dev-only-change-this-key"),
        "ALLOWED_HOSTS": old.get("ALLOWED_HOSTS", "127.0.0.1,localhost"),
        "CSRF_TRUSTED_ORIGINS": old.get("CSRF_TRUSTED_ORIGINS", ""),
        "DB_NAME": db_name,
        "DB_USER": db_user,
        "DB_PASSWORD": password,
        "DB_HOST": host,
        "DB_PORT": str(port),
        "DATABASE_URL": "",  # local .env uses the prompted DB_* values
    })
    lines = []
    for key, value in old.items():
        # Quote values safely for python-dotenv; escape slash and quote characters.
        escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'{key}="{escaped}"')
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"\nConnection successful. MariaDB version: {version}")
    print(f"Database '{db_name}' is ready (created if it did not already exist).")
    print(f"Connection settings saved to: {ENV_FILE}")
    print("The password is stored locally in .env. Do not upload .env to GitHub.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
