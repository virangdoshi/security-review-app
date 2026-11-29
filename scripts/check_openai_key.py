#!/usr/bin/env python3
"""Check whether an OpenAI API key can authenticate.

By default, reads OPENAI_API_KEY from backend/.env. Pass --env-file to check a
different dotenv file. The key is never printed. This calls GET /v1/models; it
does not generate a completion or consume model tokens.

Run from the repository root with:
    backend/.venv/bin/python scripts/check_openai_key.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from dotenv import dotenv_values
    from openai import APIConnectionError, APIStatusError, AuthenticationError, OpenAI
except ImportError as exc:
    print(
        "Missing dependency. Run this with the backend virtual environment: "
        "backend/.venv/bin/python scripts/check_openai_key.py",
        file=sys.stderr,
    )
    raise SystemExit(2) from exc


def main() -> int:
    default_env_file = Path(__file__).resolve().parents[1] / "backend" / ".env"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=Path,
        default=default_env_file,
        help=f"dotenv file to read (default: {default_env_file})",
    )
    args = parser.parse_args()

    if not args.env_file.is_file():
        print(f"Environment file not found: {args.env_file}", file=sys.stderr)
        return 2

    key = (dotenv_values(args.env_file).get("OPENAI_API_KEY") or "").strip()
    if not key:
        print(f"OPENAI_API_KEY is missing or empty in {args.env_file}", file=sys.stderr)
        return 2

    client = OpenAI(api_key=key, timeout=20, max_retries=0)
    try:
        client.models.list()
    except AuthenticationError:
        print("Authentication failed (HTTP 401). OpenAI rejected this API key.")
        return 1
    except APIStatusError as exc:
        print(
            f"OpenAI returned HTTP {exc.status_code} ({type(exc).__name__}). "
            "The key may authenticate but lack permission for the models endpoint."
        )
        return 1
    except APIConnectionError as exc:
        print(
            f"Could not connect to OpenAI ({type(exc).__name__}). "
            "Check network access and try again."
        )
        return 3
    except Exception as exc:  # Keep diagnostics useful without printing request data.
        print(f"Check failed ({type(exc).__name__}). No key value was printed.")
        return 3
    finally:
        client.close()

    print(f"Authentication succeeded for the key loaded from {args.env_file}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
