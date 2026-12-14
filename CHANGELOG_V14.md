# Version 14 – Bank and meeting cash payments

- Members can submit bank deposit/transfer evidence, upload teller, receipt or app proof, and paste bank SMS alerts.
- Bank submissions are held for review and excluded from financial totals until approved.
- Chairman, Treasurer, Financial Secretary, Admin and Superuser can review pending submissions; approved items are recorded as manual bank receipts.
- Authorised finance officers can record cash received at meetings, optionally linked to an assessment.
- Approved bank receipts and meeting cash receipts flow into existing financial reports and Excel export.
- Payment evidence is displayed to authorised finance officers in the pending review queue.
- Added `0002_payment_channels` database migration for existing deployments.

- Existing installations are upgraded automatically: the payment pages add any missing payment columns to the existing `portal_payment` table on first use. No deletion or recreation of existing payment records is required.
