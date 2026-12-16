#!/usr/bin/env python
"""
Copy one table from local MariaDB/MySQL to an already-existing Railway MySQL DB.
Default source table: uniben_alumni_table.
Destination database must already exist. Other destination tables are untouched.
"""
import getpass
import re
import sys
import pymysql
from pymysql.cursors import SSCursor

DEFAULT_TABLE = "uniben_alumni_table"
BATCH_SIZE = 1000

def ask(label, default=None):
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or (default or "")

def ask_password(label):
    return getpass.getpass(f"{label} (input hidden): ")

def connect(label):
    print(f"\n--- {label} connection parameters ---")
    host = ask("Host", "127.0.0.1" if label.startswith("LOCAL") else None)
    port_text = ask("Port", "3307" if label.startswith("LOCAL") else "3306")
    database = ask("Existing database name", "uniben_alumni_kwale" if label.startswith("LOCAL") else "")
    user = ask("Database username")
    password = ask_password("Database password")
    try:
        port = int(port_text)
    except ValueError:
        raise ValueError("Port must be a number.")
    if not all([host, database, user]):
        raise ValueError("Host, database name and username are required.")
    settings = {
        "host": host, "port": port, "user": user, "password": password,
        "database": database, "charset": "utf8mb4", "connect_timeout": 20,
        "read_timeout": 180, "write_timeout": 180,
    }
    conn = pymysql.connect(**settings, autocommit=False)
    return conn, database, settings

def qident(name):
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError("Unsafe table identifier. Use letters, numbers and underscore only.")
    return "`" + name + "`"

def main():
    print("=" * 68)
    print("UNIBEN ALUMNI KWALE BRANCH - MARIA DB TO RAILWAY MYSQL TABLE TRANSFER")
    print("=" * 68)
    print("Copies one table only. It does not create/drop the destination database.")
    table = ask("Table name", DEFAULT_TABLE)
    table_sql = qident(table)

    source = destination = None
    try:
        source, source_db, source_settings = connect("LOCAL MARIA DB SOURCE")
        destination, dest_db, _destination_settings = connect("EXISTING RAILWAY MYSQL DESTINATION")

        with source.cursor() as cur:
            cur.execute(f"SHOW CREATE TABLE {table_sql}")
            create_row = cur.fetchone()
            if not create_row:
                raise RuntimeError(f"Source table '{table}' was not found in database '{source_db}'.")
            create_sql = create_row[1]
            cur.execute(f"SHOW COLUMNS FROM {table_sql}")
            source_columns = [row[0] for row in cur.fetchall()]
            cur.execute(f"SELECT COUNT(*) FROM {table_sql}")
            total = cur.fetchone()[0]

        if not source_columns:
            raise RuntimeError("Source table has no columns.")

        with destination.cursor() as cur:
            cur.execute("SHOW TABLES LIKE %s", (table,))
            exists = cur.fetchone() is not None
            if not exists:
                cur.execute(create_sql)
                destination.commit()
                print(f"Created destination table '{table}'.")
            else:
                cur.execute(f"SHOW COLUMNS FROM {table_sql}")
                dest_columns = [row[0] for row in cur.fetchall()]
                if source_columns != dest_columns:
                    raise RuntimeError(
                        "Destination table exists but its column names/order differ from source. "
                        "No destination records were changed. Align the table schema first."
                    )

        print(f"\nSource: {source_db}.{table}")
        print(f"Destination: {dest_db}.{table}")
        print(f"Source records: {total:,}")
        print("\nChoose destination handling:")
        print("  R = Replace destination table records with source records")
        print("  A = Append source records (duplicate primary keys may stop the transfer)")
        mode = ask("Enter R or A", "R").upper()
        if mode not in ("R", "A"):
            raise RuntimeError("Invalid selection. Transfer cancelled.")

        confirmation = ask(
            f"Type {table} to confirm transfer to {dest_db}.{table}"
        )
        if confirmation != table:
            raise RuntimeError("Confirmation did not match. Transfer cancelled.")

        columns_sql = ", ".join(qident(c) for c in source_columns)
        placeholders = ", ".join(["%s"] * len(source_columns))
        insert_sql = f"INSERT INTO {table_sql} ({columns_sql}) VALUES ({placeholders})"

        # Stream from source so large tables do not need to fit in memory.
        read_conn = pymysql.connect(
            **source_settings, cursorclass=SSCursor, autocommit=True
        )
        copied = 0
        try:
            with read_conn.cursor() as read_cur, destination.cursor() as write_cur:
                read_cur.execute(f"SELECT {columns_sql} FROM {table_sql}")
                if mode == "R":
                    write_cur.execute(f"DELETE FROM {table_sql}")
                while True:
                    rows = read_cur.fetchmany(BATCH_SIZE)
                    if not rows:
                        break
                    write_cur.executemany(insert_sql, rows)
                    copied += len(rows)
                    print(f"Transferred {copied:,} / {total:,} records...", flush=True)
            destination.commit()
        except Exception:
            destination.rollback()
            raise
        finally:
            read_conn.close()

        print("\n" + "=" * 68)
        print("TRANSFER COMPLETED SUCCESSFULLY")
        print(f"Table: {table}")
        print(f"Records transferred: {copied:,}")
        print(f"Destination database: {dest_db}")
        print("No other destination tables were modified.")
        print("=" * 68)
    except Exception as exc:
        if destination:
            try:
                destination.rollback()
            except Exception:
                pass
        print(f"\nTRANSFER FAILED: {exc}")
        sys.exit(1)
    finally:
        if source:
            source.close()
        if destination:
            destination.close()

if __name__ == "__main__":
    main()
