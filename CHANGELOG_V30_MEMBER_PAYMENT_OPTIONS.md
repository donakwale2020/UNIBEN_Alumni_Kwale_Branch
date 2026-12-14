# Version 30 – Member payment options and approval routing

## Member dashboard
- Added distinct dashboard actions for Pay Dues and Pay Other Levy.
- Pay Thrift and Loan Repayment are shown only when the signed-in member has an active Thrift membership.
- Added a dedicated payment-method hub for each payment category.

## Payment methods
- Association dues and levy pages present Bank/Transfer and Paystack as separate choices.
- The Bank/Transfer route remains available when Paystack credentials are absent.
- The Thrift payment hub presents Bank/Transfer and Online (Paystack); cash is not offered as a member-submitted payment method because cash is recorded by authorised officers.
- Loan repayment lists the member's active Thrift loans and links to the existing repayment workflow.
- Existing payment evidence fields (payer name, payment date, amount, teller/reference, uploaded receipt and pasted bank alert) and existing payment records are retained.

## Approval and recording
- Pending Association bank/transfer payments remain visible to the Chairman, Treasurer and Financial Secretary through the existing pending-payment alert.
- Approval/rejection of Association bank/transfer submissions is restricted to the Treasurer or Financial Secretary (and system Superuser).
- Existing Thrift Committee approval and Thrift ledger workflows are retained.
- Existing cash meeting entry remains separate and restricted to authorised Association cash-entry officers; Paystack configuration is not a prerequisite.

## Compatibility
- No existing finance, Thrift, loan, receipt, reporting, reconciliation or cash-entry module was removed.
- No new database model or migration is required for this version.
