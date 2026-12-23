# Project Roadmap & Verified Status

Authoritative sequence from [HI-Tech-Solutions-Project-Instructions-UPDATED.md](../HI-Tech-Solutions-Project-Instructions-UPDATED.md) §17. Detailed checkpoints live in [PROJECT-PROGRESS.md](./PROJECT-PROGRESS.md).

| Phase | Deliverable | Status | Evidence / Remaining Work |
|---|---|---|---|
| **0** | Repository, agent instructions, `uv`, React/Vite, shadcn/ui, lint/test tooling, docs, Git baseline | **Completed** | Done: `git init`, `.gitignore`, `.env.example` templates, `CLAUDE.md`, `README.md`, `docs/*`, `.github/workflows/ci.yml`, `backend/app/` modular monolith + Alembic + Dockerfile + 23 passing unit tests (88% cov), superseded auth deps (`authlib`, `argon2-cffi`, `itsdangerous`) removed & `joserfc` pinned, `frontend/` brand shell + typed API client + 4 passing tests + lint/typecheck/build. |
| **1** | Supabase DEV project, hosted PostgreSQL, `pgvector`, CLI link, environment configuration, connection test | **Completed** | Hosted Supabase PostgreSQL `17.12` verified read-only over TLS via `app.scripts.check_db`; `backend/.env` & `frontend/.env` verified gitignored and valid (`sb_publishable_...`, not secret key). Enable `vector` (`pgvector`) extension before Phase 6. |
| **2** | Admin-only pre-created Supabase Auth (`/admin/login`) + session expiry (public customers order/book as guests with Review & Confirm) | **Completed** | Email/password admin-only login, 30m idle timeout + JWT expiry auto sign-out, `/admin` shell, no Google OAuth / no signup / no Phone OTP, unit tests, dashboard configured by owner. |
| **3** | FastAPI JWT/JWKS verification, profiles, `ADMIN`/`STAFF` RBAC, ownership checks, audit | **Completed** | `profiles`, `user_roles`, `audit_logs` migrated to Supabase DEV (`8776604d31fd`, RLS enabled, zero drift); `/api/v1/auth/me`, `/api/v1/admin/users`, `/api/v1/admin/audit-logs`, `grant_admin` CLI, 8 RBAC security tests (33/33 total), `AdminDashboardPage` wired to live API. |
| **4** | SQLAlchemy models and Alembic migrations; catalog, categories, admin CRUD, inventory | **Completed** | `categories`, `products`, `product_images`, `inventory_movements` migrated (`33d4afd39a45`, RLS enabled, zero drift); public Shop/Product UI, live Featured section, Admin Products & Image Upload UI (`/admin/products`), row-locked stock adjustments, magic-byte upload security, 38 backend tests passing. |
| **5** | Repair, CCTV, quotations, notifications and outbox | **Next** | Build guest repair/CCTV/quotation flows with mandatory Review & Confirm step, safe tracking reference lookup, staff status updates, notifications, and outbox. First UAT candidate. |
| **6** | AI assistant with RAG and ticket status | **Not Started** | Keep `AI_ENABLED=false` until safety & eval gates pass. |
| **7** | Guided intake, human confirmation and SSE if needed | **Not Started** | — |
| **8** | Cart, checkout, payments | **Not Started** | Requires approved policies and payment gateway approval. |
| **9** | Reports and staff AI helper | **Not Started** | — |
| **10** | GitHub CI/CD, Cloudflare Pages, Render, separate UAT/PROD Supabase, production readiness | **In Progress (CI Template Ready)** | `.github/workflows/ci.yml` created. |
| **11** | Maintenance and iteration | **Not Started** | — |
