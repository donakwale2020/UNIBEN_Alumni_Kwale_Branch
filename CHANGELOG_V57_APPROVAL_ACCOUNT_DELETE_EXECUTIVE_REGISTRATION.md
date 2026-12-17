# Version 57 – Approval reliability, account deletion and executive registration

- Made membership approval idempotent and safe against repeat submissions or double-clicks. Already-approved applications now return a clear message instead of a 404, and successful approval returns to the dashboard.
- Kept the existing one-authorised-officer approval rule and records both approval flags and the approving officer.
- Added an Admin/Superuser-only account deletion action to the existing account list. The current account and superuser accounts are protected; linked member records are retained because the member-to-user relation uses `SET_NULL`.
- Added an audit-trail entry for account deletion.
- Enabled Chairman and Secretary accounts, as well as Admin/Superuser, to register and maintain present and past executive records.
- Added present/past executive registration buttons to the Chairman and Secretary dashboard and navigation between the two registers.
- Changed executive-register return links to the dashboard so Chairman and Secretary do not encounter an Admin-only management page.
- No model or database schema changes and no migrations are required.
