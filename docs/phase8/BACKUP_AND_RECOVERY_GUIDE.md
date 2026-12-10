# Backup and Recovery Guide

Because user data spans both **PostgreSQL** (`postgres_data` volume) and **filesystem/ChromaDB artifacts** (`app_storage` and `shared_vector_store` volumes), backups must capture both together so database foreign keys and file/vector paths remain consistent.

## Backup Procedures

### 1. PostgreSQL Logical Backup

Use `pg_dump` in custom format (`-Fc`) with `--no-owner --no-acl` so backups can be restored cleanly using the non-superuser `career_app` role:

```powershell
New-Item -ItemType Directory -Force -Path backups | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"

docker compose --env-file .env.docker exec -T postgres sh -c 'PGPASSWORD="$APP_DB_PASSWORD" pg_dump -U "$APP_DB_USER" -Fc --no-owner --no-acl "$APP_DB_NAME"' > "backups/career_db_$stamp.dump"
```

### 2. Uploaded Resumes, Private Knowledge Files & ChromaDB Backup

Archive `storage` and `shared_vector_store` from `/app/data`:

```powershell
docker compose --env-file .env.docker exec -T backend tar -czf - -C /app/data storage shared_vector_store > "backups/career_storage_$stamp.tar.gz"
```

> [!TIP]
> For strict point-in-time consistency between PostgreSQL rows and ChromaDB SQLite/HNSW segments, stop the `backend` container briefly (`docker compose --env-file .env.docker stop backend`) before capturing both archives, then start `backend` again (`docker compose --env-file .env.docker start backend`).

## Recovery Procedures

### 1. Restore Storage Volumes

```powershell
docker compose --env-file .env.docker stop backend
Get-Content -Raw -Encoding Byte "backups/career_storage_<STAMP>.tar.gz" | docker compose --env-file .env.docker run --rm -T -v ai-research-career-assistant_app_storage:/app/data/storage -v ai-research-career-assistant_shared_vector_store:/app/data/shared_vector_store --entrypoint sh backend -c "tar -xzf - -C /app/data"
```

### 2. Restore PostgreSQL Database

Restore into a clean database owned by `career_app`:

```powershell
docker compose --env-file .env.docker exec -T postgres sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" psql -U postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS career_assistant; CREATE DATABASE career_assistant OWNER $APP_DB_USER;"'
Get-Content -Raw -Encoding Byte "backups/career_db_<STAMP>.dump" | docker compose --env-file .env.docker exec -T postgres sh -c 'PGPASSWORD="$APP_DB_PASSWORD" pg_restore --no-owner --no-acl -U "$APP_DB_USER" -d "$APP_DB_NAME"'
docker compose --env-file .env.docker start backend
```

## Verified Disposable Test Results

Tested on the running Docker Compose stack using a disposable temporary database `restore_test`:
- Dump size: `60,474` bytes (`pg_dump -Fc --no-owner --no-acl`).
- Restored into `restore_test` as `career_app` with `0` errors/warnings.
- Verified `12` tables restored (`11` app tables + `alembic_version`), `users = 2`, `alembic_version = 0002_add_composite_indexes`.
- Verified `storage` + `shared_vector_store` archive (`122K`) containing `resumes/`, `knowledge_docs/`, and ChromaDB `vector_stores/`.
- Dropped `restore_test` immediately without touching production container data or the native Windows PostgreSQL service.

