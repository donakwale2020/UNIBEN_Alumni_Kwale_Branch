THRIFT MIGRATION CONFLICT FIX
=============================

Problem
-------
The portal app had two migration branches:
- 0003_thriftmember_account_name
- 0003_thrift_contribution_change_cutoff

The previous 0004 migration depended only on the account_name branch and
attempted to add contribution_change_cutoff_month a second time. This caused
Django to report multiple migration leaf nodes.

Correction
----------
The 0004 migration is now a merge-only migration. It depends on BOTH 0003
migrations and has no database operations. The cutoff field is added only by
0003_thrift_contribution_change_cutoff; account_name is added only by
0003_thriftmember_account_name.

IMPORTANT
---------
1. Back up the local database before running migrations.
2. Replace the project files with this corrected package.
3. Run build.bat and choose RESUME if prompted.
4. If the build completes, run:
       python manage.py showmigrations portal
       python manage.py migrate
5. Do not delete migration files or reset the database.
6. Do not run makemigrations --merge manually; the merge migration is already
   supplied.

If Django reports "InconsistentMigrationHistory", stop and share the exact
error. Do not use --fake or delete rows from django_migrations without
checking which migrations have already been applied.
