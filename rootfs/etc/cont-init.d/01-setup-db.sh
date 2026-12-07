#!/command/with-contenv sh
# shellcheck shell=sh
set -eu

PGDATA="/var/lib/postgresql/data"
mkdir -p "${PGDATA}" /var/lib/redis /run/postgresql
# Avoid recursive ownership fixes on every boot for better restart performance.
# Full recursive chown is only needed before first database initialization, or
# when the image's postgres account has a new uid: the 0.7.8 alpha base adds the
# PGDG repository, which moved it from 101 to 997, and a data directory an
# earlier image wrote is then unreadable to the server.
if [ -s "${PGDATA}/PG_VERSION" ] &&
	[ "$(stat -c %u "${PGDATA}/PG_VERSION")" = "$(id -u postgres)" ]; then
	chown postgres:postgres "${PGDATA}" /run/postgresql
else
	chown -R postgres:postgres "${PGDATA}" /run/postgresql
	if [ -d /etc/postgresql ]; then
		chown -R postgres:postgres /etc/postgresql
	fi
fi
chown redis:redis /var/lib/redis
chmod 700 "${PGDATA}"
chmod 770 /var/lib/redis

if [ -s "${PGDATA}/PG_VERSION" ]; then
	echo "PostgreSQL database already initialized."
else
	echo "PostgreSQL database will be initialized by the postgres service on first start."
fi
