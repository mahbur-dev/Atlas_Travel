#!/usr/bin/env python
"""Consistent SQLite backup, verification and restore helpers for Atlas.

The cPanel deployment keeps its database in one SQLite file, so a plain file
copy is not a safe backup while the application is writing. This script uses
SQLite's own online backup API, then verifies the copy.

Usage
-----
    python scripts/sqlite_backup.py                       # back up to backups/
    python scripts/sqlite_backup.py --keep 14             # prune older copies
    python scripts/sqlite_restore.py backups/atlas-20261213T120000Z.sqlite3 --yes

The database path comes from ``DJANGO_DB_PATH`` (or ``--db``), so the script
works without loading Django and without a running application server.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_BACKUP_DIR = "backups"


def resolve_db_path(explicit: str | None) -> Path:
    raw = explicit or os.environ.get("DJANGO_DB_PATH") or "db.sqlite3"
    return Path(raw).expanduser().resolve()


def verify(path: Path) -> None:
    """Refuse to call a file a backup unless SQLite can read it cleanly."""
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        result = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise SystemExit(f"FAILED integrity check on {path}: {result}")
        tables = connection.execute(
            "SELECT count(*) FROM sqlite_master WHERE type = 'table'"
        ).fetchone()[0]
        if tables == 0:
            raise SystemExit(f"FAILED: {path} contains no tables")
    finally:
        connection.close()


def backup(db_path: Path, backup_dir: Path, prefix: str = "atlas") -> Path:
    if not db_path.is_file():
        raise SystemExit(f"FAILED: database file not found: {db_path}")
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = backup_dir / f"{prefix}-{stamp}.sqlite3"

    source = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        destination = sqlite3.connect(target)
        try:
            source.backup(destination)
            # The copied header still says WAL, which would leave -wal and -shm
            # sidecar files next to the backup. Switch the copy back to a
            # single self-contained file.
            destination.execute("PRAGMA journal_mode=DELETE")
            destination.commit()
        finally:
            destination.close()
    finally:
        source.close()

    verify(target)
    print(f"OK backup {target} ({target.stat().st_size} bytes)")
    return target


def prune(backup_dir: Path, keep: int) -> None:
    if keep <= 0:
        return
    backups = sorted(backup_dir.glob("atlas-20*.sqlite3"))
    for old in backups[:-keep]:
        old.unlink()
        print(f"pruned {old}")


def restore(backup_path: Path, db_path: Path, confirm: bool) -> None:
    if not confirm:
        raise SystemExit("Refusing to restore without --yes.")
    if not backup_path.is_file():
        raise SystemExit(f"FAILED: backup not found: {backup_path}")
    verify(backup_path)

    if db_path.exists():
        safety_dir = db_path.parent / DEFAULT_BACKUP_DIR
        safety = backup(db_path, safety_dir, prefix="atlas-prerestore")
        print(f"pre-restore copy saved to {safety}")

    source = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
    try:
        destination = sqlite3.connect(db_path)
        try:
            source.backup(destination)
        finally:
            destination.close()
    finally:
        source.close()
    verify(db_path)
    print(f"OK restore {backup_path} -> {db_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", help="database file (default: DJANGO_DB_PATH)")
    parser.add_argument("--out", default=DEFAULT_BACKUP_DIR, help="backup directory")
    parser.add_argument("--keep", type=int, default=0, help="keep this many recent backups")
    args = parser.parse_args()

    db_path = resolve_db_path(args.db)
    backup_dir = Path(args.out).expanduser().resolve()
    backup(db_path, backup_dir)
    prune(backup_dir, args.keep)
    return 0


if __name__ == "__main__":
    sys.exit(main())
