# V46 – Railway HTTPS and CSRF login fix

- Automatically adds `RAILWAY_PUBLIC_DOMAIN` to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- Normalises configured CSRF origins so Django 5 receives scheme-qualified origins.
- Configures Django to recognise Railway's forwarded HTTPS scheme and use secure, same-site session/CSRF cookies in production.
- Defaults `DEBUG` to false on Railway when not explicitly configured; local development retains its prior default.
- No models, migrations, database tables, or existing database records are changed by this fix.
