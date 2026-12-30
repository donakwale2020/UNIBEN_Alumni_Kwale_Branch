# V75 – Thrift schema dependency and missing site-settings repair

- Corrected the `ensure_thrift_schema` creation order so `ThriftMember` is created before `ThriftCommitteeMember` and every thrift child table is created after its referenced parent table.
- Included `ThriftFinancialYear` in the schema verification list.
- Made schema checks refresh the database table list and avoid describing absent tables.
- Improved the error message when a database rejects a foreign-key definition.
- Updated `ensure_site_settings_schema` to safely create the missing `portal_sitesettings` table when it is absent, then continue with the existing missing-column repair. Existing tables and records are not dropped or overwritten.

Run the normal build again. The schema repair commands are idempotent and preserve existing thrift and site-settings data.
