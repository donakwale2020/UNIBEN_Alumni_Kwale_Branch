# V75 – Providus Bank Transfer Recognition and Reconciliation

- Set Providus Bank as the default bank on the bank statement import screen.
- Exposed pending member bank-transfer claims, their supplied transfer references, pasted bank alert text and uploaded evidence to the Treasurer's reconciliation screen.
- Included pending bank-transfer submissions in statement-line matching candidates.
- Exact bank statement reference + amount matches now reconcile pending member submissions and post them to the member's financial record.
- Manual statement-line matching of an awaiting bank-transfer claim now confirms/posts that payment after the authorised reconciler checks the actual bank statement.
- Kept teller uploads and pasted bank alert SMS as supporting evidence only; neither alone marks a payment as paid.
- Retained audit-trail entries for automatic and manual reconciliation.

## Bank statement CSV

Required columns: Date and Credit. Optional columns: Debit, Description/Narration/Details, Reference/Transaction Reference/Transaction ID/Ref. Amounts are NGN.

## Important

No live Providus Bank API connection is claimed or configured. This release uses member-submitted alert details plus official Providus statement CSV imports. Automatic posting occurs only on exact reference-and-amount matches; other credits require authorised review.
