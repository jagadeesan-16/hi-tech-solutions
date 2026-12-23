# Project Roadmap & Verified Status

Authoritative sequence from [HI-Tech-Solutions-Project-Instructions-UPDATED.md](../HI-Tech-Solutions-Project-Instructions-UPDATED.md) §17. Detailed checkpoints live in [PROJECT-PROGRESS.md](./PROJECT-PROGRESS.md).

| Phase | Deliverable | Status | Evidence / Remaining Work |
|---|---|---|---|
| **0** | Repository, agent instructions, `uv`, React/Vite, shadcn/ui, lint/test tooling, docs, Git baseline | **Completed** | Done: `git init`, `.gitignore`, `.env.example` templates, `CLAUDE.md`, `README.md`, `docs/*`, `.github/workflows/ci.yml`, `backend/app/` modular monolith + Alembic + Dockerfile + 23 passing unit tests (88% cov), superseded auth deps (`authlib`, `argon2-cffi`, `itsdangerous`) removed & `joserfc` pinned, `frontend/` brand shell + typed API client + 4 passing tests + lint/typecheck/build. |
| **1** | Supabase DEV project, hosted PostgreSQL, `pgvector`, CLI link, environment configuration, connection test | **Completed** | Hosted Supabase PostgreSQL `17.12` verified read-only over TLS via `app.scripts.check_db`; `backend/.env` & `frontend/.env` verified gitignored and valid (`sb_publishable_...`, not secret key). Enable `vector` (`pgvector`) extension before Phase 6. |
| **2** | Supabase Auth Google + email/password, callback/redirect setup, React auth UX | **Implemented (Dashboard Setup Pending)** | `@supabase/supabase-js` (PKCE), `AuthProvider`, token hook, `/login`, `/signup`, `/forgot-password`, `/reset-password`, `/auth/callback`, protected `/account`, header controls, unit tests, and `docs/PHASE-2-GOOGLE-AUTH-SETUP.md` complete. Remaining: owner enables Google OAuth + redirect URLs in Supabase Dashboard & tests live sign-in. |
| **3** | FastAPI JWT/JWKS verification, profiles, `CUSTOMER`/`STAFF`/`ADMIN` RBAC, ownership checks, audit | **In Progress (Verifier Ready)** | `app/core/security.py` ES256/RS256/EdDSA JWKS verifier + 7 unit tests complete. Remaining: `profiles`/roles tables, `GET /api/v1/auth/me`, RBAC & ownership guards, audit log (requires Phases 1–2). |
| **4** | SQLAlchemy models and Alembic migrations; catalog, categories, admin CRUD, inventory | **Not Started** | Alembic async env skeleton ready. |
| **5** | Repair, CCTV, quotations, notifications and outbox | **Not Started** | First UAT candidate. |
| **6** | AI assistant with RAG and ticket status | **Not Started** | Keep `AI_ENABLED=false` until safety & eval gates pass. |
| **7** | Guided intake, human confirmation and SSE if needed | **Not Started** | — |
| **8** | Cart, checkout, payments | **Not Started** | Requires approved policies and payment gateway approval. |
| **9** | Reports and staff AI helper | **Not Started** | — |
| **10** | GitHub CI/CD, Cloudflare Pages, Render, separate UAT/PROD Supabase, production readiness | **In Progress (CI Template Ready)** | `.github/workflows/ci.yml` created. |
| **11** | Maintenance and iteration | **Not Started** | — |
