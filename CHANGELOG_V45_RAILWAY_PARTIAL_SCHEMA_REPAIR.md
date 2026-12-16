# V45 Railway partial-schema migration repair

- Added live inspection of managed `portal` model tables before migration.
- Creates only genuinely missing portal table structures, in foreign-key dependency order.
- Preserves all existing Railway tables and rows, including `portal_alumnielection`.
- Verifies the portal table set before Django applies/fakes the generated initial migration.
- Retains guarded `django_content_type` migration reconciliation.
- Improves deployment logs by printing the underlying management-command output.

This specifically addresses a partially imported database (for example, 50 of
51 source tables present), where `--fake-initial` otherwise attempts to replay
the entire initial portal migration and fails on an already-existing table.
