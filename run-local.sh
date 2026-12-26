#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./.env
if [ "${PGHOST:-}" = "$PWD/.pgdata" ] && ! pg_ctl -D .pgdata status >/dev/null; then
    pg_ctl -D .pgdata -l .pgdata/server.log -o "-k '$PGHOST' -h '' -p $PGPORT" start
fi
exec .venv/bin/python manage.py runserver 127.0.0.1:8000
