# V67 – Payment Data Visibility, Flexible Dues Months and Android Clipboard Repair

- The bank-transfer payment form now lists all contribution activities. Active activities are selectable; inactive activities remain visible but disabled. If there are no records, the dropdown explains that no activity has been created.
- The assessment list is explicitly scoped to the signed-in member and now explains when no individual assessment has been assigned. This avoids exposing another member's private assessment. The Financial Secretary must assign member-specific assessments before they appear.
- Assessment and contribution options carry explicit payment type and rate metadata. The dues amount is calculated from the selected monthly rate multiplied by the number of months, without parsing formatted display text.
- Monthly dues periods are numeric inputs (1–60) in bank transfer, online contribution and individual-assessment payment forms. The server continues to calculate the authoritative bank-transfer and online amounts.
- Account-copy controls have been moved outside clickable bank-selection labels to prevent Android label/checkbox click interference. Copying uses the secure Clipboard API first. If the browser blocks clipboard access, a visible selectable account-number field is shown with instructions to long-press and choose Copy; the interface no longer falsely reports success.
- Updated the same clipboard fallback on Association bank selection, bank-transfer submission and Thrift bank-transfer submission.

## Data note

FinancialAssessment records are member-specific. A member will only see assessments assigned to their own membership. ContributionActivity records are association-wide; active activities can be paid, while inactive activities are displayed but cannot be selected. No dummy assessment or contribution records are generated.
