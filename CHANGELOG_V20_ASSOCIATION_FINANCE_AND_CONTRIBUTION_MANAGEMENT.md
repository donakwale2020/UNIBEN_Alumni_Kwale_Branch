# V20 – Association Contribution and Financial Management

## Association-wide contributions
- Added contribution activity types for annual dues, special levies, occasion support, member welfare, member visits, donations and custom contributions.
- Authorised Admin, Superuser, Chairman, Secretary and Financial Secretary accounts can create activities, set minimum contribution, activity date, due date and financial year.
- All active members appear in each activity register. Members may pay above the minimum; approved actual payments are aggregated against the member.
- Activity registers show paid amounts and mark unpaid members with `X`, with paid/defaulted counts and totals.
- Added per-activity Excel exports and printable annual matrix report with dynamically generated activity columns and member totals/default counts.

## Payment methods
- Contribution activities support Paystack online payment, bank/transfer evidence submission and cash recorded by authorised officers.
- Bank submissions retain payer name, payment date, amount, receipt evidence, transfer reference and bank alert message pending approval.
- Cash receipts record payer, date, amount, optional receipt evidence and notes.
- Existing member assessments continue to support online, bank/transfer and cash recording.

## Accounting
- Added opening bank and cash balance records by financial year. Financial Secretary or Treasurer can enter them through Opening Balance Setup.
- Added expenditure register with date, category, description, payee, amount, method, reference and optional receipt evidence.
- Added restricted Financial Update Dashboard for Chairman, Secretary and Financial Secretary (plus system Superuser override), showing opening balance, confirmed income, expenditure, net movement and closing balance.
- Expanded financial statement Excel export to include a separate expenditure worksheet.
- Thrift remains in its separate ThriftPayment/ThriftMember workflow and is not included in Association income or expenditure totals.

## Existing database deployment
Run after deployment (or let the first finance/payment request create the schema):

```bash
python manage.py ensure_association_finance_schema
```

The schema command creates the three new Association finance tables and adds `Payment.contribution_activity` to an existing database. No Thrift tables or permissions are changed.

## Verification
- Python source files compiled successfully with `compileall`.
- Full Django system checks and live database/payment workflow tests were not run in this environment because Django and a project database were not installed/connected here.
