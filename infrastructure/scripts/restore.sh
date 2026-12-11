#!/usr/bin/env bash
# Restore a backup made by backup.sh.  Usage: DATABASE_URL=... ./restore.sh <backup-file>
# Stop the API and scheduler first.
set -euo pipefail
F="${1:?backup file}"
case "${DATABASE_URL:?set DATABASE_URL}" in
  sqlite:*)
    DST="${DATABASE_URL#sqlite:///}"; cp "$DST" "$DST.before-restore" 2>/dev/null || true
    if [[ "$F" == *.gz ]]; then gunzip -c "$F" > "$DST"; else cp "$F" "$DST"; fi ;;
  postgresql*)
    URL="${DATABASE_URL/+psycopg2/}"; pg_restore --clean --if-exists --no-owner -d "$URL" "$F" ;;
esac
echo "Restored from $F"
