# Full MariaDB to Railway MySQL database copy utility

Added `copy_full_database_to_railway.bat` and its Python worker
`copy_full_database_to_railway.py`. It copies all base table definitions and
existing records from a local MariaDB database to an already-created Railway
MySQL database in batches. It does not run Django migrations, fixtures,
`loaddata`, or seed scripts. See `DATABASE_COPY_MARIADB_TO_RAILWAY.md` for
usage, destructive replacement warning, and connection requirements.
