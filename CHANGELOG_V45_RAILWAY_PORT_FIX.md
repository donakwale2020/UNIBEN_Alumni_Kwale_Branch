# V45 Railway PORT startup fix

- Added `railway_start.py` to read Railway's `PORT` environment variable in Python, validate that it is a numeric TCP port, run the existing database migration/schema preparation commands, and launch Gunicorn bound to `0.0.0.0:<numeric-port>`.
- Updated the Dockerfile and Procfile to use the same startup entry point. This prevents a literal `$PORT` token from being passed to Gunicorn and avoids maintaining two different startup command paths.
- Existing Django application features and database contents are not changed by this patch. The existing migration and schema preparation commands are retained.

## Deployment

Deploy the full project to the existing Railway service. Ensure the service uses the repository's Dockerfile (Railway will detect it automatically when Dockerfile builds are enabled). Do not set `PORT` manually to the literal text `$PORT`; Railway supplies this variable. Keep the existing database environment variables unchanged.
