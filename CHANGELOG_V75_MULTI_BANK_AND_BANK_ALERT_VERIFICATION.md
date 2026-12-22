# V75 – Multiple bank support and pasted bank-alert verification

- Removed Providus-only assumptions from bank statement import and reconciliation. Officers can enter Providus, Zenith or any other configured bank name.
- Added `BankAlertVerification` to retain structured bank-alert details, the complete pasted alert, the verified payment, the authorised officer and verification timestamp.
- Added an officer workflow to paste the bank credit alert when a statement is not readily available.
- The alert amount must exactly equal the member's claimed payment amount. The officer must explicitly choose Verify & post; pasted alert text does not automatically confirm a payment.
- Bank-payment approval, statement upload, matching and reversal are available to Treasurer, Financial Secretary, Admin and Chairman (as well as superusers/appropriate explicit permissions).
- Added a reconciliation register for payments confirmed using pasted alerts.
- Added migration `0009_bank_alert_verification.py`.

## Deployment

Run `python manage.py migrate` after deploying. The new table is created by migration 0009. Test with a sample statement and a sample pasted bank alert before production use. No live bank API is configured.
