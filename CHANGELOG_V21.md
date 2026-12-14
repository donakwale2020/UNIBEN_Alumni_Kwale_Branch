# V21 – Member Payment Receipts, Thrift/Loan Payment Access and Monthly Dues

## Changes
- Added downloadable PDF receipts for confirmed Association payments, approved Thrift contributions and approved Thrift loan repayments.
- Added receipt access controls so members can access their own receipts while authorised Thrift Committee users can access relevant Thrift records.
- Enabled Thrift contribution submissions through Paystack, bank/transfer and cash. Cash and bank/transfer submissions require the Thrift Committee Chairman and Secretary to approve before crediting.
- Added member-facing loan repayment submission using Paystack, bank/transfer or cash. Loan balances are updated only after successful online verification or both required committee approvals.
- Added pending loan repayment approvals to the Thrift Committee workspace.
- Added evidence links for committee review of bank/transfer payment submissions.
- Changed Association dues handling to monthly periods, with advance payment for 1–60 months. Confirmed payment records retain the coverage start and end dates, and new advance payments begin after the latest confirmed covered period.
- Added monthly dues period selection to online, bank/transfer and officer-recorded cash payment flows.
- Added the required ReportLab dependency for server-generated PDF receipts.
- Expanded the schema setup commands to add the new fields to existing installations.

## Deployment
Install the updated requirements, then run:

```bash
python manage.py ensure_association_finance_schema
python manage.py ensure_thrift_schema
```

The commands add the new payment coverage, payer, receipt and approval fields to existing databases. Back up the database before deployment.

## Notes
- Thrift contributions require an approved Thrift membership. Thrift administration remains restricted to the Thrift Management Committee.
- Bank/transfer and cash Thrift/loan repayments remain pending until required Thrift Committee approvals are complete.
- Online Thrift and loan repayments are confirmed against Paystack before balances are updated.
- PDF receipts are issued only for confirmed/approved payments.
