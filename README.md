# JobFusion

JobFusion is a personal full-stack project I built to pull together job search, resume tailoring, and application tracking into one workflow.

The idea started from a pretty simple frustration: most job tools are good at one part of the process, but not the whole loop. I wanted one place where I could search roles, upload and manage multiple resumes, tailor documents against a job description, track applications, and experiment with different discovery providers and LLM backends without stitching together five separate apps.

This repository contains the full monorepo for that system.

## What the app does

At a high level, JobFusion gives me:

- a unified jobs workspace
- candidate profile and resume management
- AI-assisted resume tailoring and cover-letter generation
- application tracking with notes and status history
- connector management for job ingestion and discovery
- local-first infrastructure so I can run the entire stack on my machine

The jobs workflow supports a few different lanes:

- approved/public feed style connectors such as Greenhouse and Lever
- discovery connectors such as Tavily and Apify
- an experimental LinkedIn public connector for personal use and testing

On the AI side, the app is set up so I can switch providers depending on what I want to use:

- local Ollama models
- OpenAI
- OpenAI-compatible endpoints
- Azure / Microsoft Foundry-style deployments

## Repo layout

The project is organized as a monorepo:

- `apps/web` – Next.js frontend
- `apps/api` – FastAPI backend
- `docs` – deployment notes and supporting project documentation
- `docker-compose.yml` – local multi-service stack

## Frontend

The frontend is built with:

- Next.js 16
- React 19
- TypeScript
- Tailwind / custom styling
- a custom workspace UI for jobs, profile, admin, and application tracking

Main routes:

- `/`
- `/auth/sign-in`
- `/auth/register`
- `/jobs`
- `/jobs/[id]`
- `/profile`
- `/applications`
- `/admin`

## Backend

The backend is built with:

- FastAPI
- SQLAlchemy
- Alembic
- PostgreSQL
- Redis
- Celery
- OpenSearch
- S3-compatible object storage via MinIO for local development

Core backend areas include:

- auth
- jobs search and saved jobs
- candidate profile and document management
- uploads
- AI tasks
- applications
- admin connector controls
- ingestion and normalization services

## Discovery and LLM workflow

One part of the project I spent a lot of time on was the discovery pipeline.

Natural-language job queries are turned into structured search plans, then routed through a discovery connector, then normalized into the internal job model. The app now keeps those discovery results around briefly in Redis so I can navigate away from the jobs page and come back without immediately re-running a provider call.

The app also supports provider fallbacks for LLM-backed planning and normalization, so if one configured model is unavailable it can try another available provider instead of failing immediately.

## Running locally

### Option 1: full stack with Docker

From the repo root:

```bash
docker compose up --build
```

That brings up the main local stack, including:

- web
- api
- worker
- postgres
- redis
- opensearch
- minio
- linkedin helper service

Typical local URLs:

- frontend: `http://localhost:3000`
- api: `http://localhost:8000`
- MinIO console: `http://localhost:9001`
- OpenSearch: `http://localhost:9200`

### Option 2: run the frontend by itself

```bash
cd apps/web
npm install
npm run dev
```

For a production-style local frontend run:

```bash
cd apps/web
npm run build
npm run start -- --hostname 0.0.0.0
```

### Option 3: run the backend by itself

```bash
cd apps/api
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

## Environment notes

A few important environment files and settings:

- `apps/web/.env.local`
- `apps/api/.env`
- connector credentials are managed in the admin UI and stored in the database

For deployment details, see [`docs/deployment.md`](docs/deployment.md).

## Current feature set

This repo currently includes:

- multi-resume upload and active resume selection
- resume deletion and replacement support
- AI tailoring flows with generated output storage
- application tracking
- connector configuration in the admin page
- Redis-backed short-lived discovery caching
- discovery result normalization into structured job records
- experimental LinkedIn public ingestion for personal use

## Verification I ran while building this

During development I repeatedly verified the project with combinations of:

- `npm run lint`
- `npm run build`
- `python -m compileall app`
- Docker rebuilds with `docker compose up -d --build`
- live API checks for connector sync, jobs search, resume upload, and AI task execution

## Notes

This is still an actively evolving personal project, so there are parts that are intentionally experimental, especially around discovery providers and public-web job ingestion. The approved/partner connectors are the cleaner long-term path, while the discovery connectors are there so I can experiment with broader search workflows.

If you want to run this locally, the easiest place to start is the jobs page and admin page:

- use `/admin` to choose the discovery lane and configure connectors
- use `/profile` to upload resumes and choose an AI provider
- use `/jobs` to search, review, and tailor against roles
- use `/applications` to track the follow-through after tailoring is done
