# Version 89 – Password reset POST 500 hardening

- Wrapped the full password-reset POST dispatch path so unexpected exceptions return a controlled HTTP 503 page rather than a blank HTTP 500.
- Kept password-reset email/provider exceptions logged server-side with traceback details.
- Added console logging for `portal.auth_views` so Railway runtime logs capture the actual failure.
- Kept the public response generic and did not expose SMTP credentials, account existence, or internal exception details.

## Important deployment check
This defensive change prevents unhandled POST exceptions from presenting as a generic 500, but it cannot guarantee email delivery. In Railway, verify `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL`. For Gmail, use an App Password. Do not share the password or App Password in chat.

If the endpoint returns 503 after deployment, inspect Railway service runtime logs for `Password-reset form processing or email delivery failed` or `Unhandled password-reset endpoint failure`; the traceback identifies the underlying database, template, or SMTP issue.
