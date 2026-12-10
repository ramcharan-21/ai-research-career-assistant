#!/usr/bin/env bash
set -euo pipefail

# Daily off-database backup on Azure VM (PostgreSQL dump + ChromaDB/uploads volumes)
BACKUP_DIR="/home/azureuser/backups"
mkdir -p "$BACKUP_DIR"
STAMP=$(date -u +%Y%m%d_%H%M%S)

set -a
# shellcheck disable=SC1091
source /home/azureuser/app/.env.docker
set +a

PG_CLI_URL="${DATABASE_URL/postgresql+psycopg:/postgresql:}"
PG_CLI_URL="${PG_CLI_URL//$'\r'/}"
pg_dump "$PG_CLI_URL" -Fc --no-owner --no-acl > "${BACKUP_DIR}/azure_pg_${STAMP}.dump"
chmod 600 "${BACKUP_DIR}/azure_pg_${STAMP}.dump"

docker run --rm \
  -v deploy_app_storage:/data/storage:ro \
  -v deploy_shared_vector_store:/data/shared_vector_store:ro \
  -v "${BACKUP_DIR}:/backup" \
  alpine:3.20 \
  tar -czf "/backup/azure_volumes_${STAMP}.tar.gz" -C /data storage shared_vector_store
chmod 600 "${BACKUP_DIR}/azure_volumes_${STAMP}.tar.gz"

# Retain last 7 days locally on VM disk
find "$BACKUP_DIR" -type f -mtime +7 -delete
echo "Backup completed: ${STAMP}"
