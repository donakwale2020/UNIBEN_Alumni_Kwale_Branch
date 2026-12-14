# V22 – Login, Superuser Setup and User Permissions

- Updated `build.bat` so a missing Superuser always triggers Django's interactive username/email/password prompt. If a Superuser already exists, the build now explicitly asks whether another Superuser should be created.
- Corrected build failure exit handling so `run_dev.bat` does not continue to start the server after a failed build.
- Updated `run_dev.bat` to explain the administrator-account check and display the local Member Login and Admin Login URLs before starting Django.
- Made Member Login more prominent in the main navigation and added a Member Login button to the home-page hero.
- Added an Admin/Superuser-only **Add User / Permissions** page. It creates regular or staff accounts and assigns Django groups and individual permissions. It does not allow an Admin to create a Superuser; only an existing Superuser can do that.
- Added an audit-trail entry for user creation and permission assignment.

## Important
The first build after this update will prompt for Superuser credentials if the configured database has no Superuser. If one already exists, answer **Y** only when you want to create an additional Superuser; otherwise answer **N**. Member Login is available at `/login/`.
