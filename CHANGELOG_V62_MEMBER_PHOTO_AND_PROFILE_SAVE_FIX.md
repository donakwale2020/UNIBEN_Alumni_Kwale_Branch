# Version 62 – Member photograph delivery and profile-save hardening

## Fixes
- Railway media root now defaults to `/data/media` when running on Railway. Local development continues to use `<project>/media`.
- The `/media/...` route is explicitly available in both local and Railway deployments.
- Member profile updates retain the existing Member row, login, membership number, approval flags and status.
- Profile update failures are logged with a traceback and return a friendly form error instead of an unhandled generic 500.
- Audit logging failure no longer causes a profile update that has already saved successfully to appear to have failed.
- The previous passport photograph is deleted only after the database transaction commits and only when a replacement/clear action succeeds.

## Required Railway persistent-media setup
Railway containers have an ephemeral filesystem unless a Volume is mounted. To make passport photographs survive redeployments:

1. In the Railway service, add a Volume.
2. Set its mount path to `/data`.
3. Add the service variable `MEDIA_ROOT=/data/media`.
4. Redeploy the service.

The application creates the `media` directory under the mounted path automatically. Do not mount the volume at `/data/media` while also setting `MEDIA_ROOT=/data/media`; mount at `/data`.

## Existing photograph recovery
If a photograph URL returns 404 because the old file is already missing from the deployed filesystem, application code cannot recreate its bytes. Re-upload that member's photograph once after the persistent volume is configured. New and replacement photographs will then be stored under `/data/media/members/`.

## Verification
- Python syntax compilation passed for the changed Python files.
- ZIP archive integrity check passed.
- A live Railway deployment and database-backed save could not be executed from this environment; check Railway deployment logs after deploying. If the update still fails, the server log now records the precise traceback.
