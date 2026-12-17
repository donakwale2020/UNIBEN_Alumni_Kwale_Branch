# V59 – Railway duplicate-column migration fix

- Fixed startup handling for imported Railway schemas where unapplied, generated
  AddField-only migrations target columns that already exist.
- The startup script verifies every operation is AddField and every target
  column exists before recording that migration as applied.
- Mixed migrations are not faked; existing tables, columns, and rows are
  preserved.
- Addresses MySQL error 1060 for `account_name_snapshot`.
