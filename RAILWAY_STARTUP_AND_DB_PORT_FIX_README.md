# Railway startup and database port correction (V45)

## What this fixes

- The web process is started through `python railway_start.py`, which reads Railway's injected `PORT` value in Python and passes a numeric port to Gunicorn. It does not pass the literal string `$PORT` to Gunicorn.
- `railway.json` selects the repository Dockerfile and declares the safe startup command.
- Django now gives explicitly configured `DB_HOST` / `DB_PORT` (or `MYSQLHOST` / `MYSQLPORT`) precedence over `DATABASE_URL`. This prevents an old `DATABASE_URL` from silently overriding the public database endpoint.
- The database port is validated as a number. The database port is separate from Railway's web `PORT`.

## Railway service settings

1. In the **web service**, use the repository root containing `Dockerfile`, `Procfile`, `railway_start.py`, and `railway.json`.
2. In Settings, clear any old custom Start Command containing `--bind 0.0.0.0:$PORT`. If Railway requires a Start Command, use exactly: `python railway_start.py`.
3. Do not create a project variable named `PORT` with the value `$PORT`. Remove that manually-created variable if present. Railway injects `PORT` for the web service.
4. Set these variables on the **web service** using the values from your Railway MySQL service:
   - `DB_HOST=iriguchi.proxy.rlwy.net`
   - `DB_PORT=52214`
   - `DB_NAME` = the actual database name
   - `DB_USER` = the actual database username
   - `DB_PASSWORD` = the actual database password
   - `DEBUG=False`
   - `SECRET_KEY` = your existing Django secret key
   - `ALLOWED_HOSTS` = your Railway domain hostname (without `https://`)
   - `CSRF_TRUSTED_ORIGINS` = `https://` followed by your Railway domain
5. If you have `DATABASE_URL` set on the web service, this updated code will ignore it when `DB_HOST` is set. You may leave it, but check that the `DB_*` values are correct.
6. Redeploy the web service after saving the variables and settings.

## Important distinction

`DB_PORT=52214` is the public TCP proxy port for the database connection. Do **not** set the web `PORT` to 52214. Railway assigns the web `PORT` separately and the startup script reads it automatically.

If the next deployment gets past the `$PORT` error but reports `Access denied`, `Unknown database`, or connection timeout, that is a separate database credential/database-name/network issue. Check that the host and port are the **Public Network** values shown by the Railway database service, not the private/internal host and port.
