# Version 35 – Member Access, Membership Numbers and Leadership Controls

- Added sequential UBAAKW membership numbering and legacy backfill in registration order.
- Removed the member-directory Department filter.
- Member sign-up now validates the registered full name and phone and displays `Not Registered Member` for unmatched records.
- Thrift committee login creation now selects an existing active registered member and links the account to that membership record.
- Added Admin/Superuser member module permission assignment, stored on the member record and enforced for finance, payments, thrift, elections and welfare URL families.
- Restored explicit administration links for Present EXCO, Past Chairmen, Vice Chairman and Secretaries.
- Membership dues and special levy dashboard buttons remain available to all linked members; only Thrift and Loan buttons depend on active Thrift membership.

The public membership dues and special levy payment pages remain accessible to every linked active member; the Thrift module is separately permission-gated.

Legacy database compatibility: the new `Member.access_modules` column is added safely when the member registration or permission-management page is opened. No existing member/payment records are deleted.
