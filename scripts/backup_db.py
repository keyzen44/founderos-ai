"""Take a consistent backup of the FounderOS SQLite database.

Documents, exports and transcripts are stored inside the database, so this one
file is the complete data set. Secrets live in `.env`, which is not included:
keep a separate, protected copy of it.

Usage (from the repository root):
    python3 scripts/backup_db.py                 # writes backups/founderos-<UTC time>.db
    python3 scripts/backup_db.py --dest /mnt/bk  # choose another folder
"""

import argparse
import datetime as dt
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BACKEND = REPO / "backend"
PREFIX = "sqlite:///"


def sqlite_path_from_url(url: str) -> Path:
    if not url.startswith(PREFIX):
        raise ValueError("Only SQLite databases can be backed up with this script. Use your database's own backup tool.")
    raw = url[len(PREFIX):]
    path = Path(raw)
    # Relative paths are relative to the backend folder, where the server runs.
    return path if path.is_absolute() else (BACKEND / path).resolve()


def read_database_url() -> str:
    import os

    if "DATABASE_URL" in os.environ:
        return os.environ["DATABASE_URL"]
    env_file = REPO / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("DATABASE_URL="):
                return line.split("=", 1)[1].strip()
    return "sqlite:///./data/founderos.db"


def backup(source: Path, dest_dir: Path) -> Path:
    if not source.exists():
        raise FileNotFoundError(f"No database found at {source}. Start the app once, or check DATABASE_URL.")
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = dest_dir / f"founderos-{stamp}.db"
    # The SQLite backup API copies a consistent snapshot even while the server is running.
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
            result = dst.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            dst.close()
    finally:
        src.close()
    if result != "ok":
        target.unlink(missing_ok=True)
        raise RuntimeError(f"Backup failed the integrity check: {result}")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dest", default=str(REPO / "backups"), help="folder for the backup file")
    args = parser.parse_args(argv)
    try:
        source = sqlite_path_from_url(read_database_url())
        target = backup(source, Path(args.dest))
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"Backup not created: {exc}", file=sys.stderr)
        return 1
    print(f"Backup written: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
