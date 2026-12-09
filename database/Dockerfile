# Official PostgreSQL image plus PostGIS from the PGDG repository, which the base image
# already configures and which publishes PostGIS for both amd64 and arm64.
# The base image by its digest: a tag can be published again.
# Security fix by Claude (audit 2026-11-26).
FROM postgres:19@sha256:4ea94de574c17f0372722806c949757050fbb1cd7648410fe45d6bba275cc00e

RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-17-postgis-3 \
    && rm -rf /var/lib/apt/lists/*

# Runs once, when the data directory is created.
COPY init-postgis.sql /docker-entrypoint-initdb.d/10-postgis.sql
