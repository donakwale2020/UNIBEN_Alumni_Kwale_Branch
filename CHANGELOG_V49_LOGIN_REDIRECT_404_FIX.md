UNIBEN Alumni Kwale Branch - Version 49
Login redirect / 404 correction

Changes:
1. Set Django LOGIN_URL to /login/, matching the actual route in portal/urls.py.
2. Added /accounts/login/ as a compatibility alias for older links and default Django redirects.
3. Force DEBUG=False on Railway deployments to prevent public debug traceback pages. Local DEBUG remains configurable.
4. No models, database schema, migrations, or existing data were changed.

Deployment:
Replace files, commit/push to GitHub, and redeploy on Railway.
