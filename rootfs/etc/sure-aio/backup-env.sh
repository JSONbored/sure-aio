# shellcheck shell=sh
# Upstream's bin/sure-backup reads the database as POSTGRES_*; the AIO's services name
# its host and port DB_HOST and DB_PORT. Same defaults as the web and worker services.
: "${DB_HOST:=127.0.0.1}"
: "${DB_PORT:=5432}"
: "${POSTGRES_USER:=sure_user}"
: "${POSTGRES_PASSWORD:=internal_sure_pass}"
: "${POSTGRES_DB:=sure_production}"
POSTGRES_HOST="${DB_HOST}"
POSTGRES_PORT="${DB_PORT}"
: "${BACKUP_SCHEDULE:=0 2 * * *}"
: "${BACKUP_KEEP_DAYS:=7}"
: "${INSTANCE_ID:=default}"
BACKUP_DIR_IN_CONTAINER=/backups
SURE_STORAGE_DIR=/rails/storage
# The Unraid template is this install's configuration; there is no .env or compose
# file to copy into a bundle, so the bundle notes their absence.
SURE_CONFIG_DIR=/etc/sure-aio/backup-config
export POSTGRES_HOST POSTGRES_PORT POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB
export BACKUP_SCHEDULE BACKUP_KEEP_DAYS INSTANCE_ID BACKUP_DIR_IN_CONTAINER SURE_STORAGE_DIR SURE_CONFIG_DIR
