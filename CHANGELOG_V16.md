# Version 16 – Dedicated Thrift Management

- Added separate Thrift Management Team appointments, roles and access restrictions.
- Added thrift scheme settings for share value, dividend cut-off, commission ceiling, and separate member/non-member loan interest and administration fee rates.
- Added dedicated thrift registration, chairman approval of new memberships and proposed contribution changes, effective-dated contribution history, and member-facing Paystack/bank-transfer payment submission.
- Added cash, online and bank/transfer thrift payment records, dual committee approval for bank/transfer evidence, and chronological monthly contribution allocation with partial-month carry-forward.
- Added financial member, payment and loan registers with Excel exports.
- Added loan administration, separate principal/interest repayments, monthly second-Sunday interest accrual, capitalisation of unpaid interest and dated loan snapshots.
- Added dividend computation, percentage-capped admin commission, cutoff-month eligibility, member dividend lines and a print-ready bank-account payment schedule.
- Added publication of thrift reports/schedules in general Downloads with committee-member visibility restrictions.
- Removed thrift from the general dues/levy assessment and financial reporting workflow.
- Added an idempotent thrift schema bootstrap command for databases whose earlier initial migration is already marked as applied.


## Pending payment alerts refinement

- Added a persistent Association payment approval alert on the member dashboard for users in the exact Chairman, Financial Secretary and Treasurer groups. It lists every bank/transfer payment awaiting review with member name, amount, submission date and pending status; the list clears only when the payment is approved or rejected.
- Restricted the pending Association payment alert/list in Financial Reports to those same three Association roles.
- Added a prominent Thrift payment approval alert at the top of the Thrift Management workspace. It lists all pending thrift submissions with member name, amount, payment date, method and separate Chairman/Secretary approval status.
- Thrift alerts remain visible to active Thrift Management Team members until both required approvals have been completed.
