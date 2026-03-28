#!/usr/bin/env python3
"""
Test database connection and provide debugging info (MySQL via Cloud SQL Auth Proxy).
"""
import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# MySQL via Cloud SQL Auth Proxy on localhost:3306 (override with DATABASE_URL env if needed)
DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or "mysql+pymysql://user:QJ5%2AzBV%2Cy%7DX%5EP0x%40@127.0.0.1:3306/security_review"
)


def _redact_url(url: str) -> str:
    """Redact password in connection URL for safe logging."""
    if "@" in url and "://" in url:
        prefix, rest = url.split("://", 1)
        if "@" in rest:
            user_part, host_part = rest.rsplit("@", 1)
            if ":" in user_part:
                user = user_part.split(":")[0] + ":****"
            else:
                user = user_part
            return f"{prefix}://{user}@{host_part}"
    return url


def test_database():
    """Test database connection with detailed logging"""
    print("🔍 Testing database connection (MySQL)...")
    print(f"   URL (redacted): {_redact_url(DATABASE_URL)}")

    try:
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1 AS test"))
            row = result.fetchone()
            print(f"✅ Database connection successful: {row}")

            # List tables (MySQL information_schema)
            result = conn.execute(text("""
                SELECT TABLE_NAME FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = DATABASE()
                ORDER BY TABLE_NAME
            """))
            tables = [row[0] for row in result.fetchall()]
            print(f"📋 Tables found: {tables}")

            if "analyses" in tables:
                result = conn.execute(text("SELECT COUNT(*) FROM analyses"))
                count = result.fetchone()[0]
                print(f"📊 Rows in analyses: {count}")
            else:
                print("⚠️  'analyses' table not found (ok if DB just created)")

        return True

    except SQLAlchemyError as e:
        print(f"❌ Database connection failed: {e}")
        print(f"Error type: {type(e).__name__}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


if __name__ == "__main__":
    success = test_database()
    sys.exit(0 if success else 1)
