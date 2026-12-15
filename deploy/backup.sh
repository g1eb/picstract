#!/bin/sh
# Nightly backup: the database and the panel drawings, into /var/backups/picstract.
# Keeps two weeks. Run by picstract-backup.timer; can also be run by hand with sudo.
set -eu

APP=/opt/picstract
MEDIA=/var/lib/picstract/media
DEST=/var/backups/picstract
DAY=$(date +%F)

mkdir -p "$DEST"
chmod 700 "$DEST"

# A file is written as .part and renamed once complete, so a failed run never leaves a backup
# that looks whole. Whatever a failed run leaves behind is removed.
trap 'rm -f "$DEST"/*.part' EXIT

# The database, as SQL. pg_dump runs inside the postgres container, which knows the user and name.
docker compose -f "$APP/compose.prod.yml" exec -T postgres \
    sh -c 'pg_dump --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"' \
    | gzip > "$DEST/db-$DAY.sql.gz.part"
mv "$DEST/db-$DAY.sql.gz.part" "$DEST/db-$DAY.sql.gz"
echo "Database: $DEST/db-$DAY.sql.gz"

# The drawings. Until the first paper is drawn there are none, and no folder for them.
if [ -d "$MEDIA/panels" ]; then
    tar -czf "$DEST/panels-$DAY.tar.gz.part" -C "$MEDIA" panels
    mv "$DEST/panels-$DAY.tar.gz.part" "$DEST/panels-$DAY.tar.gz"
    echo "Drawings: $DEST/panels-$DAY.tar.gz"
else
    echo "Drawings: none yet"
fi

# Older than two weeks: gone.
find "$DEST" -maxdepth 1 -type f -name '*.gz' -mtime +14 -delete
