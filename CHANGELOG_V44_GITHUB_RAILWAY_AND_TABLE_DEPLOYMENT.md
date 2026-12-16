# Version 44 – GitHub, Railway and Database Deployment Scripts

- Refined `push_to_github.bat` to preserve the existing `origin` repository URL and the `main` branch identity. It only asks for a URL when no origin exists, and changing an existing origin requires confirmation.
- Refined `deploy_railway.bat` to use the currently authenticated Railway account, verify the linked project, link an existing project when needed, and deploy to the existing web service. It does not run `railway login`, use `--new`, or intentionally rename the Railway project/service.
- Added `deploy_uniben_table_to_railway.bat` and `transfer_uniben_table_to_railway.py` to copy the `uniben_alumni_table` table from local MariaDB to an already-existing Railway MySQL database.
- The transfer prompts for source and destination host, port, database, username and hidden password. The destination database is not created.
- The transfer offers Replace or Append, confirms the table name before changing destination records, checks existing table columns, streams records in batches, and rolls back the destination data transaction on insertion errors.
- Only the selected table is copied; other Railway tables are not modified.
