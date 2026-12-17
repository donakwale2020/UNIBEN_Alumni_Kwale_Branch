# V61 – Railway migration Field.column AttributeError fix

- Fixed the migration reconciliation crash caused by reading `.column` from
  an unbound Django migration field.
- The database column is now derived from `db_column` or the migration field
  name, with `_id` handling for foreign-key and one-to-one fields.
- Retained V60's safe adoption of existing portal tables and columns.
- No existing database tables or records are dropped or truncated.
