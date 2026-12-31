# Version 90 – Password reset aligned with LG Financial Management

- Replaced the custom password-reset subclass with Django's built-in PasswordResetView, using the same standard authentication workflow as the working LG Financial Management project.
- Kept the UNIBEN password-reset templates and route names.
- Aligned SMTP backend selection/default host/timeout behaviour with the LG project. DEFAULT_FROM_EMAIL remains optional and falls back to EMAIL_HOST_USER or a non-delivery local sender.
- Changed MemberModuleAccessMiddleware so anonymous requests and unrelated public paths do not trigger database schema introspection or membership-number maintenance. This is important because middleware runs before the password-reset view and cannot be protected by view-level exception handling.

## Railway variables for actual email delivery

Set these on the UNIBEN web service:

- EMAIL_HOST=smtp.gmail.com
- EMAIL_PORT=587
- EMAIL_USE_TLS=true
- EMAIL_USE_SSL=false
- EMAIL_HOST_USER=the sending Gmail address
- EMAIL_HOST_PASSWORD=the Google App Password

DEFAULT_FROM_EMAIL is optional; if omitted, Django uses EMAIL_HOST_USER. Do not set EMAIL_BACKEND to the console backend on Railway if actual email delivery is required. If EMAIL_BACKEND is absent, the project selects SMTP when both EMAIL_HOST_USER and EMAIL_HOST_PASSWORD are present; otherwise it selects the console backend.

## Verification

Python syntax compilation and ZIP integrity are checked during packaging. Actual Railway SMTP delivery still requires deployment and a test against a registered member email address.
