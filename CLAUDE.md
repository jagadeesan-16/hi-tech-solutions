# Agent Instructions — HI-Tech Solutions

Read [HI-Tech-Solutions-Project-Instructions-UPDATED.md](./HI-Tech-Solutions-Project-Instructions-UPDATED.md) completely before planning, coding, reviewing, changing the database, deploying, or touching security configuration. It is the primary source of truth.

## Non-Negotiable Rules

1. **Architecture:** React + TypeScript + Vite frontend (`frontend/`), FastAPI + SQLAlchemy + Alembic backend (`backend/`), Supabase Auth + hosted PostgreSQL/pgvector + Storage, GitHub Actions CI/CD, Cloudflare Pages (frontend), Render (API/worker).
2. **Auth boundary:** Supabase Auth owns Google OAuth, email/password sign-up/sign-in, email verification, and password recovery. FastAPI verifies Supabase-issued access JWTs via JWKS and enforces application RBAC (`CUSTOMER`, `STAFF`, `ADMIN`) and ownership. Phone OTP is deferred.
3. **Migration ownership:** Alembic is the sole owner of application PostgreSQL schema migrations. Do not create competing Supabase CLI schema histories for application tables.
4. **Honesty:** Never fabricate prices, stock, contacts, warranties, testimonials, certifications, delivery promises, coverage, or policies. Store unconfirmed business details in `business_settings`.
5. **Secrets & approvals:** Never commit `.env`, ask for secrets in chat, or expose server secrets in `VITE_*`/logs/prompts. Require explicit approval before destructive actions, credential/scope changes, paid resources, or production deployments.
6. **Docs sync:** Keep `docs/DECISIONS.md`, `docs/ROADMAP.md`, `.env.example`, and the master instruction file synchronized.
