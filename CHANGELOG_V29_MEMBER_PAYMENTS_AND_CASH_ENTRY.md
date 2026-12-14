# Version 29 – Member payment workflow and restricted cash deposit entry

## Member payment workflow
- Members can open the payment area directly from their own member dashboard.
- The personal Financial Portal provides online payment through the existing Paystack flow.
- Members can also make a bank transfer/deposit and submit their teller, transfer receipt, alert evidence or transaction message through the existing bank-payment submission form.
- Existing member-only payment queries and receipt history remain scoped to the logged-in member.
- Payment submissions by bank/transfer remain pending review and are included in financial reports only after approval.
- Added clearer payment choices and direct dashboard links without replacing existing payment modules.

## Cash deposit entry permissions
- Restricted the Association cash-deposit entry page to the Financial Secretary, Treasurer, Chairman and system Superusers.
- Removed general Secretary, Admin-group and generic `view_payment` permission as sufficient authority to enter cash deposits.
- Applied the same role rule to both the cash-entry view and the visibility of its button in Financial Reports.
- Existing finance review, reporting, approval, bank reconciliation and other modules retain their previous permissions and behaviour.
- Existing Thrift Management cash recording remains unchanged as part of the separate Thrift module.
