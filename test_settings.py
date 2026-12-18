from config.settings import *

# The project currently has no generated portal migrations in this archive.
# Sync the portal app tables into an in-memory SQLite database for tests.
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
MIGRATION_MODULES = {"portal": None}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
