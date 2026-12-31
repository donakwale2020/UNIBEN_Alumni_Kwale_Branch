# Version 93 – Railway password-reset worker timeout correction

## Evidence from Railway
The supplied `error3_120238.txt` shows Gunicorn `handle_abort`, followed by
`SystemExit: 1` and a worker exit. This is consistent with Gunicorn aborting a
worker after its default request timeout. It is not an SMTP authentication
traceback and does not prove the SMTP server is the root cause.

## Changes
- Set Django SMTP `EMAIL_TIMEOUT` to 8 seconds by default, bounded to 3–10
  seconds even if an environment override is supplied.
- Increased Gunicorn worker timeout to 90 seconds so a slow SMTP attempt can
  raise its own timeout exception and the password-reset view can log it and
  return its controlled response rather than being killed at the default
  30-second worker timeout.
- Enabled Gunicorn error/access output on stdout/stderr for Railway visibility.
- Added a safe log entry before password-reset email processing. It records
  the configured email backend and timeout, but never logs the email address,
  password, or reset token.

## What this proves / does not prove
The worker-abort log is addressed by this change. It does not establish that
SMTP credentials, host, TLS, or Railway outbound SMTP connectivity are valid.
After deployment, retry once and inspect Runtime Logs for the `Password-reset
POST accepted` entry and any subsequent `Password-reset ... failed` traceback.
