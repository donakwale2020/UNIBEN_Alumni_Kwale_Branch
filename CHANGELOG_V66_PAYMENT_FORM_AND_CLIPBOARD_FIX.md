# V66 – Payment Form, Dues Period and Clipboard Refinements

- Expanded the member payment form's assessment choices to include all non-thrift assessments assigned to the signed-in member, rather than filtering them by the current payment tab.
- Expanded the contribution activity list to show all active contribution activities and display each activity's type and minimum amount.
- Replaced the fixed months dropdown with a numeric whole-month input (1–60), allowing entries such as 1, 2, 3, 4, etc.
- For monthly dues, calculate the payable amount from the selected monthly dues rate multiplied by the entered number of months. The server recalculates this amount as well, so the submitted amount cannot be changed by editing the page.
- Improved account-number copying on member payment options, bank-transfer submission and thrift payment pages. The UI now reports success only when the browser confirms copying; it uses a secure clipboard API when available, a selection-based fallback, and a manual copy prompt when browser restrictions prevent clipboard access.
- Updated the cash-payment months field to accept a numeric month count.
