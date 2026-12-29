#!/bin/sh
# Runs once, on an empty volume: one database and one user per service.
set -eu
create() {
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres \
    -v name="$1" -v db="$1_db" -v password="$2" <<'SQL'
CREATE USER :"name" PASSWORD :'password';
CREATE DATABASE :"db" OWNER :"name";
REVOKE CONNECT ON DATABASE :"db" FROM PUBLIC;
SQL
}
create customer "$CUSTOMER_DB_PASSWORD"
create contact "$CONTACT_DB_PASSWORD"
create deal "$DEAL_DB_PASSWORD"
create activity "$ACTIVITY_DB_PASSWORD"
