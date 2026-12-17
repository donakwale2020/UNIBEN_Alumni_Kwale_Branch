V60 RAILWAY MIGRATION REPAIR

Problem:
Railway reports MySQL/MariaDB error 1060, Duplicate column name
'account_name_snapshot', while running Django migrations.

Cause:
The Railway database already has the column, but its corresponding Django
migration is not recorded as applied. --fake-initial does not reliably repair
a partially imported schema where only some migration operations are already
present.

V60 change:
railway_start.py now applies the migration plan operation by operation.
For portal migrations only:
- An existing CreateModel table is adopted instead of being recreated.
- An AddField operation is skipped only when its exact target column already
  exists in the target table.
- Django still advances the migration state for skipped operations.
- Missing tables/columns and other migration operations are still applied.
- Existing tables and rows are not dropped or truncated.

Deployment:
1. Replace the GitHub project with the V60 full project, or copy the files in
   the modified-files archive into the repository, preserving folder paths.
2. Commit and push to GitHub.
3. Allow Railway to redeploy.
4. Check deployment logs for the message "Migration plan completed".
5. Do not delete the Railway database or its existing tables.

Important:
The supplied log confirms the duplicate-column failure. This archive has been
checked for ZIP integrity and Python syntax; a live Railway deployment cannot
be confirmed from this environment.
