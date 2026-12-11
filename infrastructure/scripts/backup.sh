#!/usr/bin/env bash
# Database backup. SQLite: consistent online copy via the backup API. PostgreSQL: pg_dump (custom format).
# Usage: DATABASE_URL=... ./backup.sh [backup_dir]     Schedule daily via cron, keep 14 copies.
set -euo pipefail
DIR="${1:-./backups}"; mkdir -p "$DIR"; TS=$(date -u +%Y%m%dT%H%M%SZ)
case "${DATABASE_URL:?set DATABASE_URL}" in
  sqlite:*)
    SRC="${DATABASE_URL#sqlite:///}"
    python3 -c "import sqlite3,sys;s=sqlite3.connect(sys.argv[1]);d=sqlite3.connect(sys.argv[2]);s.backup(d);d.close()" "$SRC" "$DIR/foodsave-$TS.sqlite"
    gzip "$DIR/foodsave-$TS.sqlite" ;;
  postgresql*)
    URL="${DATABASE_URL/+psycopg2/}"
    pg_dump --format=custom --no-owner "$URL" > "$DIR/foodsave-$TS.dump" ;;
  *) echo "Unsupported DATABASE_URL"; exit 1 ;;
esac
ls -1t "$DIR"/foodsave-* | tail -n +15 | xargs -r rm --
echo "Backup written to $DIR (timestamp $TS)"
