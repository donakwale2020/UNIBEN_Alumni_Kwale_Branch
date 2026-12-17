# Version 62 – Railway member-login CSRF origin fix

## Change
- Added the HTTPS wildcard trusted origin for Railway-generated `*.up.railway.app` service hostnames.
- Retained the explicit `CSRF_TRUSTED_ORIGINS` and `RAILWAY_PUBLIC_DOMAIN` handling.
- CSRF middleware and token validation remain enabled; this does not bypass CSRF protection.

## Reason
The member login flow can reach the same deployed service through its Railway-generated hostname. If the hostname differs from the configured public domain, Django may reject a subsequent POST with `403 CSRF verification failed`.

## Deployment
Push the updated project to GitHub and allow Railway to redeploy. Do not set `CSRF_COOKIE_DOMAIN` to the shared `railway.app` domain. Keep the deployed service URL consistent when testing.
