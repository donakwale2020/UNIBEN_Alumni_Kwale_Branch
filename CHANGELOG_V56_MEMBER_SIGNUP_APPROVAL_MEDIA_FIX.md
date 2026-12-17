# Version 56 – Member sign-up, approval dashboard and photograph display

- Replaced free-text member-name entry during account creation with a dropdown of ACTIVE members who do not yet have a linked login.
- Signup validates the selected member record and the registered phone number; member identity remains tied to the selected database record.
- Added pending membership application lists and approve actions to dashboards for authorised Admin, Chairman and Secretary accounts.
- Added an explicit dashboard logout button for members and executive users.
- Added member photograph and profile actions to the member dashboard.
- Made static asset URLs root-relative so images and other static assets resolve correctly from nested routes.
- Made MEDIA_ROOT configurable for Railway persistent-volume storage and documented the required Railway volume setup.
- No database schema changes or migrations are required.
