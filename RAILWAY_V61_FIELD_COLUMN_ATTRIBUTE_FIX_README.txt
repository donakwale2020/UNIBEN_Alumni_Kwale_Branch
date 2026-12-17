V61 – RAILWAY MIGRATION FIELD COLUMN FIX

The V60 deployment log showed:
AttributeError: 'CharField' object has no attribute 'column'.

Cause:
A Django migration operation contains an unbound Field instance. Its .column
property is not populated until the field is attached to a model. V60 tried to
read operation.field.column while checking whether a column already existed.

Fix:
V61 derives the database column name safely:
- use field.db_column when explicitly configured;
- otherwise use the migration operation's field name;
- append _id for ForeignKey/OneToOneField columns when no db_column is set.

The existing-table and existing-column adoption logic is retained. Existing
Railway data is not deleted, dropped, or truncated.

Deployment:
1. Extract V61 full ZIP, or copy the modified files ZIP into the project while
   preserving file paths.
2. Commit and push to GitHub.
3. Let Railway redeploy.
4. Check logs for "Migration plan completed".
5. Do not delete the Railway database.

Validation performed:
- railway_start.py passed Python syntax compilation.
- ZIP archives passed integrity checks.
- A live Railway deployment has not been run from this environment.
