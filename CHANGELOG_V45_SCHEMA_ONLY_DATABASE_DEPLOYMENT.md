# V45 database copy utility refinement

Changed the MariaDB-to-Railway utility to deploy the schema of one selected source database only. It creates all base table structures without copying application/business rows. The only data exception is Django Admin/Superuser accounts (`auth_user.is_staff=1` or `is_superuser=1`) and the minimum linked group/permission/content-type records needed for their access. No seeds, fixtures, migrations, sessions, or admin logs are imported. See `DATABASE_COPY_MARIADB_TO_RAILWAY.md`.
