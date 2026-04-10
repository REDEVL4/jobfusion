# JobFusion Deployment Guide

## Local development

1. Copy `apps/api/.env.example` to `apps/api/.env` if you want custom values.
2. Copy `apps/web/.env.example` to `apps/web/.env.local`.
3. Run `docker compose up --build`.
4. Open:
   - Frontend: `http://localhost:3000`
   - API: `http://localhost:8000`
   - MinIO console: `http://localhost:9001`
   - OpenSearch: `http://localhost:9200`

## Production shape

### Frontend

- Deploy `apps/web` to `Vercel`.
- Set:
  - `NEXT_PUBLIC_API_URL=https://api.your-domain.com/api`

### Backend

- Deploy `apps/api` and the supporting services to a Linux Docker host.
- Put `api`, `worker`, `postgres`, `redis`, and `opensearch` behind your normal host hardening and backups.
- Prefer managed object storage in production; keep `MinIO` only if you need the self-hosted fallback.
- Front the backend with HTTPS and set:
  - `API_PUBLIC_URL=https://api.your-domain.com`
  - `CORS_ORIGINS=https://your-vercel-project.vercel.app,https://your-domain.com`
  - `DATABASE_URL=postgresql+psycopg://...`
  - `REDIS_URL=redis://...`
  - `JWT_SECRET=<strong-secret>`
  - `S3_*` values for your production bucket

## Vercel checklist

- Root directory: `apps/web`
- Build command: `npm run build`
- Install command: `npm install`
- Output: default Next.js output

## Backend host checklist

- Run `alembic upgrade head` before starting the API.
- Keep `CELERY_TASK_ALWAYS_EAGER=false` in production so worker execution stays async.
- Back up Postgres and the object store.
- Restrict admin endpoints or move them behind real admin auth before public launch.

