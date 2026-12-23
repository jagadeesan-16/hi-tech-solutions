# HI-Tech Solutions

Full-stack business website, product catalog, repair and CCTV booking platform, customer portal, staff/admin console, and AI assistant for **HI-Tech Solutions** (India).

> **Source of truth:** See [HI-Tech-Solutions-Project-Instructions-UPDATED.md](./HI-Tech-Solutions-Project-Instructions-UPDATED.md).

## Current Status

**Phase 0 (Baseline & Tooling)** — in progress. No live backend API, database connection, authentication, or business data is wired yet. See [docs/ROADMAP.md](./docs/ROADMAP.md) and [docs/DECISIONS.md](./docs/DECISIONS.md).

## Approved Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, shadcn/ui, React Router, TanStack Query, React Hook Form, Zod
- **Backend:** Python 3.13, `uv`, FastAPI, Pydantic v2, SQLAlchemy 2.x async, Alembic, psycopg 3
- **Platform:** Supabase (Auth + hosted PostgreSQL + `pgvector` + Storage) — separate DEV, UAT, PROD projects
- **AI (Phase 6+, disabled by default):** LangChain 1.x, LangGraph 1.x, `langchain-postgres`
- **CI/CD & Hosting (Phase 10):** GitHub Actions, Cloudflare Pages (frontend), Render (API/worker)

## Local Verification Commands

```powershell
# Frontend
cd frontend
npm ci
npm run lint
npm run typecheck
npm test
npm run build

# Backend (once backend/app and dependencies are finalized)
cd backend
uv sync --frozen
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest --cov=app
```

## Security Notice

- Never commit `.env` files, database credentials, OAuth secrets, service-role keys, or customer data.
- Copy `frontend/.env.example` → `frontend/.env` and `backend/.env.example` → `backend/.env` locally only.
- Business details (contacts, address, GST, pricing, warranty/return policies) are unconfirmed until verified in `business_settings`.
