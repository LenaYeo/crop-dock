#!/bin/bash
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE DATABASE langfusedb;
    GRANT ALL PRIVILEGES ON DATABASE langfusedb TO crop;
EOSQL
