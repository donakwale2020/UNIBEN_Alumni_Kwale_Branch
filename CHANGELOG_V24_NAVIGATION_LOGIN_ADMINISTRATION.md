# Navigation refinement

- Member Login remains visible in the navigation for both authenticated and unauthenticated visitors. For signed-in members it links to the member dashboard.
- Added a visible Logout button for authenticated users.
- Added an Administration dropdown for Admin-group members and Superusers, with links to Website Administration, User Accounts & Permissions, Create Staff Account, and Django Administration.
- Added a shared `is_system_admin` navigation context flag using the same Admin-group/Superuser rule used by the portal.
