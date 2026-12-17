# V60 – Railway partial migration adoption

- Fixed the repeated MySQL/MariaDB error 1060 for the existing
  `account_name_snapshot` column.
- Replaced the narrow AddField-only migration reconciliation with safe,
  operation-level adoption for existing portal tables and columns.
- Existing `CreateModel` tables are not recreated.
- Existing `AddField` columns are not added a second time.
- Other migration operations continue to run normally.
- No existing table or row is dropped or truncated.

The supplied Railway log shows the same duplicate-column error after V59.
