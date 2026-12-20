# Thrift Committee Login Recognition and Mobile Table Fix

## Changes
- Active appointments are now eligible for committee-login creation even when the appointment currently points to an existing ordinary Association user account.
- Creating the dedicated committee login updates only the appointment's user link. The old Association user account is not deleted or modified.
- Appointments already using the generated committee usernames (`chairman`, `secretary`, or `memberN`) are excluded from the pending-login list to avoid duplicate committee credentials.
- Sequential `memberN` numbering counts generated committee usernames rather than unrelated pre-existing usernames.
- The appointments table now has a minimum readable width and horizontal scrolling on narrow screens, preventing words from wrapping one character at a time.

## Deployment
No database schema migration is required for these changes. Replace the modified `portal/views.py` and `portal/templates/portal/thrift_committee_manage.html` files, then restart the application.
