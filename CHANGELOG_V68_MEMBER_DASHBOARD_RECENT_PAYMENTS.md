# V68 – Member Dashboard Recent Payments

- Added a member-scoped recent association payments query to the main dashboard.
- Added a Recent Payments table to each linked member's dashboard, showing date, purpose, reference, amount, and current status.
- Includes bank transfer submissions while awaiting verification, as well as successful, manual, pending, and failed association payments.
- Receipt links are displayed only for successful or manually confirmed payments.
- Added regression tests for visibility of the signed-in member's payment and exclusion of another member's payment.
- No database schema changes or migrations are required.

## Verification

Python compilation and archive integrity are checked during packaging. Django integration tests could not be executed in the build environment because Django is not installed and package installation is unavailable in this environment. Run `python manage.py test portal` in the project's normal Django environment.
