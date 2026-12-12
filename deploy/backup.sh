#!/usr/bin/env bash
# Nightly Postgres dump, deleted after 30 days (Privacy Policy promise: deleted data gone within 30 days).
# Cron: 15 3 * * * /opt/lumen/deploy/backup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
DIR="${BACKUP_DIR:-$HOME/lumen-backups}"
mkdir -p "$DIR"
OUT="$DIR/lumen-$(date +%F).sql.gz"
docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -U lumen lumen | gzip > "$OUT.tmp"
mv "$OUT.tmp" "$OUT"
find "$DIR" -name 'lumen-*.sql.gz' -mtime +29 -delete
