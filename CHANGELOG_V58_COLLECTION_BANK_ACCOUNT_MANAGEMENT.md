# Version 58 – Collection Bank Account Management

- Added central Association bank account management for Admin, Chairman and Treasurer.
- Added separate Thrift bank account management for Admin/Superuser and the Thrift Committee Chairman/Secretary.
- Supports multiple accounts for membership dues, special levies, other Association collections, Thrift contributions, loan repayments and loan administration fees.
- Members are shown only active accounts with a complete bank name, account name and account number.
- Bank/transfer submission forms require selection of a matching active account for Association payments, Thrift contributions and Thrift loan repayments.
- Captures the selected bank account details on new payment records so later edits or deactivation do not change the account information associated with an existing submission.
- Added account activation/deactivation, editing and audit trail entries.
- Uses the project's runtime schema compatibility approach to create the new account table and add snapshot columns to existing databases without dropping or recreating existing records.

Deployment note: deploy the full archive through the existing GitHub/Railway workflow. The new schema is created/extended on first use of the relevant finance screens.
