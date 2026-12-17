# Version 62 – Bank Selection and Copyable Account Details

- Added single-choice checkbox selection for Association dues/levy and Thrift contribution collection accounts on the member payment options page.
- The Bank / Transfer action now carries the selected account into the payment form.
- Selected bank name, account name and account number are displayed automatically in the payment form and the selected account ID is submitted for server-side validation and payment-account snapshotting.
- Added one-click copy controls for account numbers on the payment options and payment submission screens, with a clipboard fallback for browsers without Clipboard API access.
- Existing account visibility rules remain in force: only active accounts with complete bank name, account name and account number are offered to members.
