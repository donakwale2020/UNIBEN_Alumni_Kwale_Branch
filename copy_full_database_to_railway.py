#!/usr/bin/env python
"""Copy selected MariaDB database schema to Railway MySQL.

Creates every BASE TABLE in the selected source database, but copies NO
application/business records. The sole data exception is Django Admin and
Superuser login accounts from auth_user (is_staff=1 OR is_superuser=1),
plus the minimum Django group/permission/content-type rows linked to them.
No migrations, fixtures, loaddata, seed scripts, sessions or admin logs run.
"""
import getpass
import re
import sys
import pymysql

IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_]+$")


def ask(label, default=""):
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or default


def ask_password(label):
    return getpass.getpass(f"{label} (input hidden): ")


def qi(value):
    if not IDENTIFIER_RE.fullmatch(value):
        raise ValueError("Use only letters, numbers and underscores in database/table names.")
    return f"`{value}`"


def connect_database(label, local=False):
    print(f"\n--- {label} ---")
    host = ask("Host", "127.0.0.1" if local else "")
    port_text = ask("Port", "3307" if local else "3306")
    database = ask("Database name", "uniben_alumni_kwale" if local else "")
    username = ask("Database username", "root" if local else "")
    password = ask_password("Database password")
    try:
        port = int(port_text)
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise ValueError("Port must be a number between 1 and 65535.")
    if not host or not database or not username:
        raise ValueError("Host, database name and username are required.")
    qi(database)
    conn = pymysql.connect(host=host, port=port, user=username, password=password,
        database=database, charset="utf8mb4", connect_timeout=25,
        read_timeout=300, write_timeout=300, autocommit=False)
    return conn, database


def list_tables(conn):
    with conn.cursor() as cur:
        cur.execute("SHOW FULL TABLES")
        rows = cur.fetchall()
    return sorted(row[0] for row in rows if str(row[1]).upper() == "BASE TABLE")


def insert_rows(destination, table, rows):
    if not rows:
        return 0
    columns = list(rows[0].keys())
    col_sql = ", ".join(qi(c) for c in columns)
    placeholders = ", ".join(["%s"] * len(columns))
    sql = f"INSERT INTO {qi(table)} ({col_sql}) VALUES ({placeholders})"
    values = [tuple(row[c] for c in columns) for row in rows]
    with destination.cursor() as cur:
        cur.executemany(sql, values)
    destination.commit()
    return len(rows)


def fetch_by_ids(source, table, id_column, ids):
    ids = sorted(set(int(x) for x in ids if x is not None))
    if not ids:
        return []
    marks = ",".join(["%s"] * len(ids))
    with source.cursor(pymysql.cursors.DictCursor) as cur:
        cur.execute(f"SELECT * FROM {qi(table)} WHERE {qi(id_column)} IN ({marks})", ids)
        return list(cur.fetchall())


def copy_admin_accounts_and_access(source, destination, tables):
    """Copy staff/superuser login rows and only their linked auth metadata."""
    if "auth_user" not in tables:
        raise RuntimeError("The selected database has no Django auth_user table; cannot preserve Admin/Superuser logins.")
    with source.cursor(pymysql.cursors.DictCursor) as cur:
        cur.execute("SELECT * FROM `auth_user` WHERE `is_staff`=1 OR `is_superuser`=1")
        users = list(cur.fetchall())
    if not users:
        print("  No Admin/Superuser accounts found (auth_user is_staff/is_superuser).")
        return 0
    insert_rows(destination, "auth_user", users)
    user_ids = [u["id"] for u in users]
    copied = len(users)
    user_group_rows = fetch_by_ids(source, "auth_user_groups", "user_id", user_ids) if "auth_user_groups" in tables else []
    user_perm_rows = fetch_by_ids(source, "auth_user_user_permissions", "user_id", user_ids) if "auth_user_user_permissions" in tables else []
    if user_group_rows:
        insert_rows(destination, "auth_user_groups", user_group_rows)
    if user_perm_rows:
        insert_rows(destination, "auth_user_user_permissions", user_perm_rows)

    group_ids = [r["group_id"] for r in user_group_rows]
    group_rows = fetch_by_ids(source, "auth_group", "id", group_ids) if group_ids and "auth_group" in tables else []
    if group_rows:
        insert_rows(destination, "auth_group", group_rows)
    group_perm_rows = fetch_by_ids(source, "auth_group_permissions", "group_id", group_ids) if group_ids and "auth_group_permissions" in tables else []
    if group_perm_rows:
        insert_rows(destination, "auth_group_permissions", group_perm_rows)

    permission_ids = [r["permission_id"] for r in user_perm_rows + group_perm_rows]
    permission_rows = fetch_by_ids(source, "auth_permission", "id", permission_ids) if permission_ids and "auth_permission" in tables else []
    if permission_rows:
        insert_rows(destination, "auth_permission", permission_rows)
    content_type_ids = [r["content_type_id"] for r in permission_rows]
    content_type_rows = fetch_by_ids(source, "django_content_type", "id", content_type_ids) if content_type_ids and "django_content_type" in tables else []
    if content_type_rows:
        insert_rows(destination, "django_content_type", content_type_rows)
    return copied


def main():
    print("=" * 76)
    print("UNIBEN ALUMNI KWALE BRANCH - DATABASE STRUCTURE DEPLOYMENT")
    print("SELECTED MARIADB DATABASE  --->  RAILWAY MYSQL")
    print("=" * 76)
    print("Copies ALL table structures from the selected source database.")
    print("Copies NO member, payment, thrift, announcement or other business records.")
    print("ONLY exception: Django Admin/Superuser login accounts and linked access metadata.")
    print("Does not run migrations, fixtures, loaddata or seed scripts.\n")
    source = destination = None
    try:
        source, source_db = connect_database("LOCAL MARIADB SOURCE", local=True)
        destination, destination_db = connect_database("RAILWAY MYSQL DESTINATION")
        if source_db == destination_db and source.host == destination.host and source.port == destination.port:
            raise RuntimeError("Source and destination appear to be the same database connection.")
        source_tables = list_tables(source)
        if not source_tables:
            raise RuntimeError("No source base tables were found.")
        with source.cursor() as cur:
            cur.execute("SELECT VERSION()"); source_version = cur.fetchone()[0]
        with destination.cursor() as cur:
            cur.execute("SELECT VERSION()"); destination_version = cur.fetchone()[0]
        print("\nSOURCE")
        print(f"Database: {source_db}\nServer: {source_version}\nTables: {len(source_tables)}")
        print("\nDESTINATION")
        print(f"Database: {destination_db}\nServer: {destination_version}")
        with destination.cursor() as cur:
            cur.execute("SHOW FULL TABLES")
            existing = cur.fetchall()
        print("\nDestination handling:")
        print("  R = REPLACE destination tables with selected source database structure")
        print("  A = ABORT if destination already contains tables")
        mode = ask("Choose R or A", "A").upper()
        if mode not in ("R", "A"):
            raise RuntimeError("Invalid selection. Transfer cancelled.")
        if mode == "A" and existing:
            raise RuntimeError("Railway database is not empty. Choose R only after backup, or use an empty database.")
        print("\nDATA POLICY:")
        print("  All application/business tables: STRUCTURE ONLY (zero rows).")
        print("  auth_user: only is_staff=1 OR is_superuser=1 accounts.")
        print("  Linked Django groups/permissions/content types: only those needed by those accounts.")
        confirm = ask(f"Type the exact destination database name '{destination_db}' to continue")
        if confirm != destination_db:
            raise RuntimeError("Confirmation did not match. No changes made.")

        with destination.cursor() as cur:
            cur.execute("SET FOREIGN_KEY_CHECKS=0")
            if mode == "R":
                # Drop views first, then tables. Views are not recreated.
                for row in existing:
                    if str(row[1]).upper() == "VIEW":
                        cur.execute(f"DROP VIEW IF EXISTS {qi(row[0])}")
                for row in existing:
                    if str(row[1]).upper() == "BASE TABLE":
                        cur.execute(f"DROP TABLE IF EXISTS {qi(row[0])}")
            destination.commit()

        print("\nCreating table structures...")
        for i, table in enumerate(source_tables, 1):
            with source.cursor() as cur:
                cur.execute(f"SHOW CREATE TABLE {qi(table)}")
                result = cur.fetchone()
            with destination.cursor() as cur:
                cur.execute(result[1])
            destination.commit()
            print(f"  [{i}/{len(source_tables)}] {table}")

        print("\nCopying permitted login records only...")
        # Keep FK checks disabled while restoring the selected auth rows;
        # their referenced groups/permissions/content types are inserted in
        # dependency-safe batches below, then constraints are re-enabled.
        with destination.cursor() as cur:
            cur.execute("SET FOREIGN_KEY_CHECKS=0")
        destination.commit()
        admin_count = copy_admin_accounts_and_access(source, destination, source_tables)
        with destination.cursor() as cur:
            cur.execute("SET FOREIGN_KEY_CHECKS=1")
        destination.commit()
        print("\n" + "=" * 76)
        print("DATABASE STRUCTURE DEPLOYMENT COMPLETED")
        print(f"Source database: {source_db}")
        print(f"Destination database: {destination_db}")
        print(f"Table structures created: {len(source_tables)}")
        print(f"Admin/Superuser accounts copied: {admin_count}")
        print("Business/application records copied: 0")
        print("Seed/fixture imports: NOT RUN")
        print("Django migrations: NOT RUN")
        print("Views/stored routines: NOT copied")
        print("=" * 76)
        print("Next: deploy/run the application's normal Django migrations on Railway.")
    except Exception as exc:
        if destination:
            try:
                destination.rollback()
                with destination.cursor() as cur:
                    cur.execute("SET FOREIGN_KEY_CHECKS=1")
                destination.commit()
            except Exception:
                pass
        print(f"\nDATABASE STRUCTURE DEPLOYMENT FAILED: {exc}")
        print("If REPLACE had started, the Railway database may be partially recreated.")
        print("Restore your Railway backup before retrying if necessary.")
        sys.exit(1)
    finally:
        if source: source.close()
        if destination: destination.close()


if __name__ == "__main__":
    main()
