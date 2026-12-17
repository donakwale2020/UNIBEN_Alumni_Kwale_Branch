# V51 – Membership Sign-up Security Audit

## Changes made
- Removed the public registered-members table from the membership application page. It exposed names, membership numbers, statuses and registration dates to unauthenticated visitors.
- Removed account-number backfills, membership-number renumbering, legacy approval activation and other bulk data changes from anonymous sign-up page visits and self-service account creation.
- Added input length and format validation for registered names, Nigerian phone numbers and usernames.
- Added an eight-failure / 15-minute sign-up identity-check throttle, keyed to the submitted identity and remote address.
- Kept membership account creation restricted to an ACTIVE member with no linked user, matching the registered full name and registered phone.
- Added a database row lock and a second eligibility check to prevent concurrent account creation for the same member.
- Kept password validation through Django's configured password validators.
- Kept member self-registration as a normal user account; it does not grant staff, Admin or Superuser status.
- Changed the account-created audit entry to avoid storing the new member's username in the event description.
- Added browser-side input limits as a usability layer; server-side validation remains authoritative.

## Review findings
- The account-creation URL is intentionally public, but only creates a normal member account after matching an ACTIVE member record.
- Staff account creation and member approval remain protected by authentication and role checks; approval is POST-only.
- No hard-coded passwords, API keys or secret keys were found in the scanned project source. `.env.example` contains placeholders.
- The scan found ordinary subprocess use in `railway_start.py` for launching the web server and expected HTTPS calls to Paystack. These are not sign-up backdoors.
- External Bootstrap CDN assets remain in the base template; they are not part of the sign-up identity check.

## Deployment notes
- No database schema change or migration is required for these edits.
- The throttle uses Django's configured cache. If multiple Railway replicas are used, configure a shared cache backend so the rate limit is consistent across replicas.
- Run the normal project test/deploy process after replacing the project files.
