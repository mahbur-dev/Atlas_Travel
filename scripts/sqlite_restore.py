#!/usr/bin/env python
"""Restore an Atlas SQLite backup, safely.

    python scripts/sqlite_restore.py backups/atlas-20261213T120000Z.sqlite3 --yes

The backup is integrity-checked first. If a live database already exists it is
copied to ``<database directory>/backups/`` before anything is overwritten, so a
restore can itself be undone.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlite_backup import resolve_db_path, restore  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", help="backup file to restore")
    parser.add_argument("--db", help="target database file (default: DJANGO_DB_PATH)")
    parser.add_argument("--yes", action="store_true", help="confirm the overwrite")
    args = parser.parse_args()

    restore(
        Path(args.backup).expanduser().resolve(),
        resolve_db_path(args.db),
        args.yes,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
