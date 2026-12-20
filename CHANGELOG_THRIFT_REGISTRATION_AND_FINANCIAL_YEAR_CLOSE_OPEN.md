# Thrift registration and financial-year controls

- Approved thrift members can update phone and bank account details at any time without changing contribution amounts. Updates are audited; historical payment snapshots and receipts remain unchanged.
- Proposed contribution changes continue to obey the configured contribution-change cut-off month.
- Added financial-year status and separate Chairman/Secretary closure confirmations. Dividend computation must exist before closure.
- Opening the next year is restricted to the Thrift Chairman or Secretary and requires the preceding year to be closed.
- Closing a year does not delete financial history or loans. Existing outstanding loans remain available for repayments after year-end.
- Apply migration with `python manage.py migrate`.
