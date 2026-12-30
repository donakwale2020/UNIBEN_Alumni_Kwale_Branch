# V80 – Forgot Password Template Resolution Fix

## Problem
Selecting **Forgot Password?** opened Django's technical Template-loader error instead of the password recovery form. The V79 archive contains the recovery templates under `portal/templates/portal/`, but the deployed runtime was not resolving the app-template copy.

## Fix
- Added project-level fallback copies of all six password-recovery templates under `templates/portal/`.
- Kept the existing `portal/templates/portal/` copies intact.
- The existing `TEMPLATES['DIRS']` setting already includes `BASE_DIR / 'templates'`, so Django can now resolve the recovery templates through the project-level filesystem loader before trying app directories.
- Preserved the existing secure Django password-reset routes, token validation, email template and subject template.
- No database schema or migration changes.

## Deployment
Deploy the updated project. For actual email delivery, configure a working production email backend and SMTP credentials in Railway variables (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, and `DEFAULT_FROM_EMAIL`). Do not use the console email backend for production delivery.
