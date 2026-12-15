#!/bin/sh
# Nightly backup: the database and the panel drawings, into /var/backups/picstract.
# Keeps two weeks. Run by picstract-backup.timer; can also be run by hand with sudo.
set -eu

APP=/opt/picstract
DEST=/var/backups/picstract
DAY=$(date +%F)

mkdir -p "$DEST"
chmod 700 "$DEST"

# The database, as SQL. pg_dump runs inside the postgres container, which knows the user and name.
docker compose -f "$APP/compose.prod.yml" exec -T postgres \
    sh -c 'pg_dump --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"' \
    | gzip > "$DEST/db-$DAY.sql.gz.part"
mv "$DEST/db-$DAY.sql.gz.part" "$DEST/db-$DAY.sql.gz"

# The drawings.
tar -czf "$DEST/panels-$DAY.tar.gz.part" -C /var/lib/picstract/media panels
mv "$DEST/panels-$DAY.tar.gz.part" "$DEST/panels-$DAY.tar.gz"

# Older than two weeks: gone.
find "$DEST" -maxdepth 1 -type f -name '*.gz' -mtime +14 -delete

echo "Backed up to $DEST: db-$DAY.sql.gz, panels-$DAY.tar.gz"
