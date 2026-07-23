#!/usr/bin/env python3
"""
Copy data from local PostgreSQL to Google Cloud SQL (MySQL).

Prerequisites:
  - Local PostgreSQL running with existing security_review data
  - Cloud SQL Auth Proxy running (e.g. ./start-cloud-sql-proxy.sh) so MySQL is on 127.0.0.1:3306
  - Target MySQL schema already created (run: python init_db.py with TARGET URL)

Environment:
  SOURCE_DATABASE_URL  - PostgreSQL source (e.g. postgresql://user:pass@127.0.0.1:5432/security_review)
  TARGET_DATABASE_URL  - MySQL target (e.g. mysql+pymysql://user:pass@127.0.0.1:3306/security_review)
  Optional: --truncate  - Truncate each target table before copy (default: skip tables that have rows)
  Optional: --dry-run  - Only connect and list tables, do not copy

Usage:
  cd backend
  export SOURCE_DATABASE_URL='postgresql://user:password@127.0.0.1:5432/security_review'
  export TARGET_DATABASE_URL='mysql+pymysql://user:password@127.0.0.1:3306/security_review'
  python copy_postgres_to_cloud_sql.py [--truncate] [--dry-run]

  Local Postgres with no password: use postgresql://postgres@127.0.0.1:5432/security_review
  and in pg_hba.conf add for TCP: host all all 127.0.0.1/32 trust
  Or use Unix socket as postgres user: sudo -u postgres python copy_postgres_to_cloud_sql.py
  with SOURCE_DATABASE_URL='postgresql://postgres@/security_review'
"""

import argparse
import json
import os
import sys
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import urlparse, unquote, quote
from uuid import UUID

# Load .env from backend or project root
try:
    from dotenv import load_dotenv
    load_dotenv()
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
except ImportError:
    pass

SOURCE_URL = os.getenv("SOURCE_DATABASE_URL")
TARGET_URL = os.getenv("TARGET_DATABASE_URL") or os.getenv("DATABASE_URL")

# Optional: inject Postgres password from env so it doesn't need to be in .env
_postgres_pass = os.getenv("POSTGRES_PASSWORD") or os.getenv("SOURCE_PASSWORD")
if SOURCE_URL and "postgresql" in SOURCE_URL:
    from urllib.parse import urlunparse
    u = urlparse(SOURCE_URL)
    if _postgres_pass:
        new_netloc = f"{u.username}:{quote(_postgres_pass)}@{u.hostname or ''}:{u.port}" if u.port else f"{u.username}:{quote(_postgres_pass)}@{u.hostname or ''}"
        SOURCE_URL = urlunparse((u.scheme, new_netloc, u.path, u.params, u.query, u.fragment))
    elif u.password is None and u.username:
        # No password in URL: use "user:@host" so driver sends explicit empty password (for trust auth)
        new_netloc = f"{u.username}:@{u.hostname or ''}:{u.port}" if u.port else f"{u.username}:@{u.hostname or ''}"
        SOURCE_URL = urlunparse((u.scheme, new_netloc, u.path, u.params, u.query, u.fragment))

# Tables to copy in dependency-safe order (parents before children)
TABLES = [
    "users",
    "documents",
    "analyses",
    "knowledge_sources",
    "chat_sessions",
    "chat_messages",
    "feedback",
    "integration_credentials",
    "user_integration_credentials",
    "integration_states",
    "document_indices",
    "user_settings",
    "user_api_keys",
    "custom_knowledge_sources",
    "threat_model_configs",
    "system_settings",
    "schema_migrations",
]


def _serialize(val):
    """Convert Postgres types to values safe for MySQL."""
    if val is None:
        return None
    if isinstance(val, (UUID, date, datetime)):
        return str(val)
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (dict, list)):
        return json.dumps(val) if val is not None else None
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    return val


def _parse_mysql_url(url):
    """Parse mysql+pymysql://user:pass@host:port/db into kwargs for pymysql."""
    u = urlparse(url)
    if u.scheme and "mysql" not in u.scheme:
        return None
    path = (u.path or "/").strip("/")
    db = path.split("?")[0] or "security_review"
    return {
        "host": u.hostname or "127.0.0.1",
        "port": u.port or 3306,
        "user": unquote(u.username) if u.username else "user",
        "password": unquote(u.password) if u.password else "",
        "database": db,
        "charset": "utf8mb4",
    }


def main():
    parser = argparse.ArgumentParser(description="Copy data from PostgreSQL to Cloud SQL (MySQL)")
    parser.add_argument("--truncate", action="store_true", help="Truncate target table before copy")
    parser.add_argument("--dry-run", action="store_true", help="Only connect and list tables")
    parser.add_argument(
        "--use-socket",
        action="store_true",
        help="Connect to Postgres via Unix socket (no password). Run as: sudo -u postgres python copy_postgres_to_cloud_sql.py --use-socket",
    )
    args = parser.parse_args()

    if not SOURCE_URL or "postgresql" not in SOURCE_URL:
        print("SOURCE_DATABASE_URL must be set and point to PostgreSQL (e.g. postgresql://user:pass@127.0.0.1:5432/security_review)")
        sys.exit(1)
    if not TARGET_URL or "mysql" not in TARGET_URL:
        print("TARGET_DATABASE_URL or DATABASE_URL must be set and point to MySQL (e.g. mysql+pymysql://user:pass@127.0.0.1:3306/security_review)")
        sys.exit(1)

    from sqlalchemy import create_engine, text, inspect
    from sqlalchemy.exc import SQLAlchemyError

    u = urlparse(SOURCE_URL)
    dbname = (u.path or "/").strip("/").split("?")[0] or "security_review"
    pg_user = u.username or "postgres"
    no_pass = u.password is None or unquote(u.password or "") == ""

    print("Connecting to source (PostgreSQL)...")
    try:
        import psycopg2
        if args.use_socket:
            # Unix socket: peer auth, no password. Must run as postgres OS user.
            def _connect():
                return psycopg2.connect(
                    host="/var/run/postgresql",
                    port=int(u.port or 5432),
                    dbname=dbname,
                    user=pg_user,
                    password="",
                    connect_timeout=10,
                )
            source_engine = create_engine("postgresql://", creator=_connect)
        elif no_pass:
            # TCP with no password (needs trust in pg_hba or will fail)
            def _connect():
                return psycopg2.connect(
                    host=u.hostname or "127.0.0.1",
                    port=int(u.port or 5432),
                    dbname=dbname,
                    user=pg_user,
                    password="",
                    connect_timeout=10,
                )
            source_engine = create_engine("postgresql://", creator=_connect)
        else:
            pg_args = {"sslmode": "disable"} if (u.hostname or "").strip() in ("127.0.0.1", "localhost") else {}
            source_engine = create_engine(SOURCE_URL, connect_args=pg_args)

        with source_engine.connect() as c:
            c.execute(text("SELECT 1"))
        print("  OK")
    except Exception as e:
        err = str(e).lower()
        if "no password supplied" in err or "fe_sendauth" in err:
            print("  Failed: Postgres is requiring a password for TCP connections.")
            print("  Run as postgres user (no pg_hba change needed):")
            print("    cd backend && sudo -u postgres python copy_postgres_to_cloud_sql.py --use-socket")
            print("  (.env is loaded so DATABASE_URL for MySQL is used automatically)")
            print("  Or allow TCP without password: sudo ./scripts/enable_postgres_trust_local.sh")
            print("  Or set password: POSTGRES_PASSWORD=yourpass python copy_postgres_to_cloud_sql.py")
        elif "peer authentication failed" in err:
            print("  Failed: Must run as postgres OS user when using socket.")
            print("    cd backend && sudo -u postgres python copy_postgres_to_cloud_sql.py --use-socket")
        else:
            print(f"  Failed: {e}")
        sys.exit(1)

    print("Connecting to target (MySQL)...")
    try:
        target_engine = create_engine(TARGET_URL)
        with target_engine.connect() as c:
            c.execute(text("SELECT 1"))
        print("  OK")
    except Exception as e:
        print(f"  Failed: {e}")
        sys.exit(1)

    if args.dry_run:
        print("\nDry run: listing tables and row counts (source).")
        with source_engine.connect() as conn:
            for table in TABLES:
                try:
                    r = conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
                    n = r.scalar()
                    print(f"  {table}: {n} rows")
                except Exception as e:
                    print(f"  {table}: error - {e}")
        print("\nExiting (dry run).")
        return

    mysql_kw = _parse_mysql_url(TARGET_URL)
    if not mysql_kw:
        print("Could not parse TARGET_DATABASE_URL for MySQL.")
        sys.exit(1)

    import pymysql
    tgt_raw = pymysql.connect(**mysql_kw)
    try:
        tgt_raw.cursor().execute("SET FOREIGN_KEY_CHECKS = 0")
        tgt_raw.commit()
    except Exception:
        pass

    try:
        for table in TABLES:
            try:
                insp = inspect(source_engine)
                if table not in insp.get_table_names():
                    print(f"  [{table}] skip (not in source)")
                    continue
            except Exception:
                pass

            with source_engine.connect() as src_conn:
                try:
                    src_conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))
                except SQLAlchemyError:
                    print(f"  [{table}] skip (missing or empty in source)")
                    continue

                # Get column names from source
                result = src_conn.execute(text(f"SELECT * FROM {table} LIMIT 0"))
                columns = list(result.keys())
                if not columns:
                    print(f"  [{table}] skip (no columns)")
                    continue

                rows = src_conn.execute(text(f"SELECT * FROM {table}")).fetchall()
                count = len(rows)
                if count == 0:
                    print(f"  [{table}] 0 rows")
                    continue

                # Optionally truncate target
                if args.truncate:
                    with tgt_raw.cursor() as cur:
                        cur.execute(f"TRUNCATE TABLE `{table}`")
                    tgt_raw.commit()

                cols = ", ".join(f"`{c}`" for c in columns)
                placeholders = ", ".join("%s" for _ in columns)
                sql = f"INSERT IGNORE INTO `{table}` ({cols}) VALUES ({placeholders})"

                def row_tuple(r):
                    # Row may be Row or RowProxy; support both index and name access
                    return tuple(_serialize(r[c] if hasattr(r, "__getitem__") else getattr(r, c)) for c in columns)

                data = [row_tuple(r) for r in rows]

                try:
                    with tgt_raw.cursor() as cur:
                        cur.executemany(sql, data)
                    tgt_raw.commit()
                    print(f"  [{table}] {len(data)} rows copied")
                except Exception as e:
                    print(f"  [{table}] executemany failed: {e}; trying row-by-row...")
                    inserted = 0
                    with tgt_raw.cursor() as cur:
                        for i, row in enumerate(data):
                            try:
                                cur.execute(sql, row)
                                inserted += 1
                            except Exception as row_err:
                                print(f"    Row {i} error: {row_err}")
                    tgt_raw.commit()
                    print(f"  [{table}] {inserted}/{len(data)} rows copied")
    finally:
        try:
            tgt_raw.cursor().execute("SET FOREIGN_KEY_CHECKS = 1")
            tgt_raw.commit()
        except Exception:
            pass
        tgt_raw.close()

    print("\nDone.")


if __name__ == "__main__":
    main()
