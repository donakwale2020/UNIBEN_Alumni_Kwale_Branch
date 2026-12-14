# UNIBEN Alumni Kwale Branch – Version 35 implementation notes

## Changes in this update

- Member numbers use the `UBAAKW001` sequence. On the first request after deployment, existing member records are ordered by `joined_at` and primary key and assigned numbers starting at `UBAAKW001`. New registrations receive the next sequence number. The same assignment is also applied to new Member records saved through the Django model.
- Removed the Department filter from the public member directory.
- Added public Sign Up access from the login navigation. Sign-up requires the exact registered full name and registered phone number, and only an active, fully approved member without an existing login can create an account. An unmatched record displays `Not Registered Member`.
- Thrift committee account creation and appointments now select an existing registered member from a dropdown and link the login to that membership record.
- Added an Admin/Superuser `ASSIGN MEMBER PERMISSIONS` page. It stores module grants on the Member record before or after sign-up. The grants are automatically honoured for the linked account.
- Added server-side URL-family enforcement for Finance Management, Thrift, E-Voting and Welfare modules. Member dues and special levy payment routes remain available to all linked members and are not gated by Thrift membership.
- Added visible navigation links for Membership Dues and Special Levy.
- Restored dedicated leadership buttons for Present EXCO, Past Chairmen, Vice Chairman and Secretaries. The past-leadership buttons preselect the relevant leadership category.

## Database compatibility

The supplied project has no conventional portal migration history for this change. To preserve existing deployments, the new `Member.access_modules` column is added safely at runtime by the middleware if it is missing. The existing Member table is retained. The first application request also performs the membership-number backfill in original registration order.

For Railway, deploy the complete project ZIP and allow the web process to start. Back up the database before deploying, as the first request normalises existing membership numbers to the requested UBAAKW sequence.

## Important verification note

Python source compilation (`compileall`) was completed. A full Django system check and database integration test could not be run in this build environment because Django and the project's database dependencies are not installed here. Run `python manage.py check` and test the flows against a backup/local database before production deployment.

## Member sign-up security

Sign-up matches the exact registered full name and phone number. This is a basic ownership check, not an OTP-based verification. For stronger protection, add SMS/email one-time verification before allowing account creation.
