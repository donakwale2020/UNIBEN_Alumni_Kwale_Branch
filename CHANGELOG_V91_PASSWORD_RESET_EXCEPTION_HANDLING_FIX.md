# Version 91 - Password-reset exception handling and LG email parity

## Root cause found in the V90 comparison
V90 had switched the active URL route back to Django's unwrapped `PasswordResetView`. That removed the defensive `SafePasswordResetView` POST exception handling previously present in V89. SMTP, database, or template exceptions could therefore again become an unhandled HTTP 500.

## Changes
- Restored `SafePasswordResetView` as the active `/password/reset/` endpoint.
- Logs the full exception traceback to Railway stdout without exposing secrets or internals to the browser.
- Returns a controlled HTTP 503 response on password-reset POST failures, including a template-free fallback if database-backed context processors fail while rendering the branded page.
- Skips the optional `SiteSettings` database lookup on password-reset pages so the reset form and completion pages do not depend on that unrelated table.
- Aligned email backend selection with the working LG Financial Management project: `EMAIL_HOST` activates SMTP; without it Django uses the console backend.
- `DEFAULT_FROM_EMAIL` remains optional and falls back to `EMAIL_HOST_USER` or a non-delivery local sender.

## Railway configuration
For actual delivery, set `EMAIL_HOST=smtp.gmail.com`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=true`, `EMAIL_USE_SSL=false`, `EMAIL_HOST_USER` to the sending Gmail address, and `EMAIL_HOST_PASSWORD` to its Google App Password. Do not set `EMAIL_BACKEND` to the console backend in Railway. `DEFAULT_FROM_EMAIL` is optional.

## Verification
Python syntax compilation and ZIP integrity are checked during packaging. Actual Railway SMTP delivery cannot be verified without deploying and testing against the live service. If a failure remains, the exact traceback is logged by `portal.auth_views` in Railway runtime logs.
