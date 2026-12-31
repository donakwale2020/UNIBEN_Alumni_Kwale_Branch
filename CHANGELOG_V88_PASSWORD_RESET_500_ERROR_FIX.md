# V88 – Password Reset Internal Server Error Fix

## Changes
- Routed the project-level `password_reset` endpoint through `SafePasswordResetView`.
- Catches email-provider and reset-template exceptions so a mail delivery failure returns a clear form-level error instead of HTTP 500.
- Logs the full exception server-side as `Password reset email delivery failed` for Railway runtime diagnosis.
- Keeps Django's non-enumerating behaviour: unknown/unusable email addresses do not reveal whether an account exists.
- Displays non-field errors in both password reset template locations.
- No database migration or schema change.

## Railway email configuration
For Gmail SMTP, configure these Railway service variables (never put credentials in source code):
- `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`
- `EMAIL_HOST=smtp.gmail.com`
- `EMAIL_PORT=587`
- `EMAIL_USE_TLS=True`
- `EMAIL_USE_SSL=False`
- `EMAIL_HOST_USER=your dedicated sending Gmail address`
- `EMAIL_HOST_PASSWORD=your Google 16-character App Password` (not the normal Gmail password)
- `DEFAULT_FROM_EMAIL` set to the same sending address

If using another provider, use that provider's SMTP host, port and TLS/SSL settings. Do not set both TLS and SSL to True.

## Verification
Python syntax compilation was run on the modified Python files. A live SMTP delivery test requires the actual Railway environment variables and provider access, which are not included in the project ZIP. After deployment, test with a registered email and inspect Railway runtime logs if delivery fails.
