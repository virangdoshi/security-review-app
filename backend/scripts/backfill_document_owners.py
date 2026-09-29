#!/usr/bin/env python
"""Backfill documents.user_id from owning analyses (Postgres).

For each document with a null user_id that has exactly one distinct non-null
analysis owner, stamp that owner onto the document.

Usage (from backend/, DATABASE_URL pointing at the target DB):

    python -m scripts.backfill_document_owners --dry-run
    python -m scripts.backfill_document_owners

Compose:

    docker compose -f docker-compose.prod.yml --env-file .env exec backend \\
      python -m scripts.backfill_document_owners --dry-run
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import text

# Make ``app.*`` importable when run as a script.
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))

from app.database import SessionLocal  # noqa: E402

_SQL = text(
    """
UPDATE documents d
SET user_id = a.user_id
FROM (
  SELECT document_id, MIN(user_id) AS user_id
  FROM analyses
  WHERE user_id IS NOT NULL
  GROUP BY document_id
  HAVING COUNT(DISTINCT user_id) = 1
) a
WHERE d.id = a.document_id AND d.user_id IS NULL
"""
)

_COUNT_CANDIDATES = text(
    """
SELECT COUNT(*) FROM documents d
WHERE d.user_id IS NULL
  AND EXISTS (
    SELECT 1 FROM analyses a
    WHERE a.document_id = d.id AND a.user_id IS NOT NULL
  )
"""
)

_COUNT_AMBIGUOUS = text(
    """
SELECT COUNT(*) FROM (
  SELECT document_id
  FROM analyses
  WHERE user_id IS NOT NULL
  GROUP BY document_id
  HAVING COUNT(DISTINCT user_id) > 1
) t
JOIN documents d ON d.id = t.document_id AND d.user_id IS NULL
"""
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report candidate counts without updating rows.",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        candidates = int(db.execute(_COUNT_CANDIDATES).scalar() or 0)
        ambiguous = int(db.execute(_COUNT_AMBIGUOUS).scalar() or 0)
        print(f"null-owner documents with at least one analysis owner: {candidates}")
        print(f"null-owner documents with conflicting analysis owners (skipped): {ambiguous}")

        if args.dry_run:
            print("dry-run: no rows updated")
            return 0

        result = db.execute(_SQL)
        db.commit()
        print(f"updated: {result.rowcount}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
