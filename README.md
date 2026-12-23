# HI-Tech Solutions

Full-stack business website, product catalog, mobile & laptop repair booking, CCTV installation & quotation system, guest order tracking, dynamic business/GPay settings, and a built-in zero-external-API admin assistant for **HI-Tech Solutions** (India).

> **Source of truth:** [HI-Tech-Solutions-Project-Instructions-UPDATED.md](./HI-Tech-Solutions-Project-Instructions-UPDATED.md) · **Test Cases:** [docs/TEST-CASES.md](./docs/TEST-CASES.md) · **Production Deploy:** [docs/PHASE-10-DEPLOYMENT-GUIDE.md](./docs/PHASE-10-DEPLOYMENT-GUIDE.md)

---

## Project Overview

HI-Tech Solutions is built around a **zero-friction guest customer flow** and a **strictly locked-down admin/staff console**, designed to run completely on **free-tier infrastructure** with **zero external AI API costs** and **zero payment gateway fees**:

- **Public Customers (No Login Required):** Browse live products & availability, submit **repair requests**, **CCTV quotation requests**, and **product orders** with a mandatory **2-step Review & Confirm** step (`confirmed: true`), and track status or accept quotations at `/track` using their reference number + phone number.
- **Admin & Staff Only Login (`/admin/login`):** Pre-created Supabase Auth email/password accounts only (public signups disabled; no Google OAuth; no Phone OTP). FastAPI verifies asymmetric JWT/JWKS cryptographically and **denies by default** unless the user holds an active `ADMIN` or `STAFF` role in PostgreSQL (`user_roles`). Includes a **30-minute idle session timeout** and automatic redirect on token expiry.
- **Dynamic Business Settings & 16-Hour Schedule (`/admin/settings`):** Mobile number, WhatsApp override, email, address, HTTPS map URL, service area, **16-hour working hours default**, About text, GSTIN, Warranty, Privacy Notice, and Terms live in PostgreSQL (`business_settings`) and update `/contact`, `/about`, `/privacy`, `/terms`, footer, order confirmation, and `/track` dynamically. Contact/GPay values remain unset until entered in Production.
- **GPay-Only Payments (Dynamic Mobile Number + Manual Verification):** Every guest order defaults server-side to `payment_method = "GPAY"`, `payment_status = "PENDING_VERIFICATION"`. The GPay number falls back automatically to the business phone (with optional override / UPI ID + `upi://pay` link). Clients can **never** mark orders paid — staff/admin verify payments manually with an optional UTR in `/admin/operations` (audit-logged).
- **Built-In Admin Assistant (`/admin/assistant`, Zero External API):** `ADMIN`-only deterministic SQLAlchemy reports, exact reference (`HT-REP-`, `HT-ORD-`, `HT-CCTV-`, `HT-QT-`) & 10-digit phone lookup, verified operations playbooks, and an **admin-editable Knowledge Base** backed by **PostgreSQL Full-Text Search** (`tsvector` + GIN index) with `ILIKE` fallback.

---

## System Architecture

```text
Browser (React 19 SPA on Cloudflare Pages)
   │  HTTPS + CSP/HSTS (_headers) + SPA routing (_redirects)
   ├── Guest reads & 2-step confirmed submissions (no login)
   ├── Admin/Staff JWT (Supabase Auth email/password, 30-min idle expiry)
   ▼
FastAPI Modular Monolith (Docker on Render)
   │  Sliding-window rate limiter • Strict CORS allowlist • JWKS verifier
   │  Standard error envelope • Audit logging • Magic-byte image validation
   ├──► Supabase PostgreSQL 17 (TLS sslmode=require, Alembic, 15/15 tables RLS enabled)
   └──► Supabase Storage private bucket (`product-images`, prod) / local `media/` (dev)
```

---

## Technology Stack & Why Each Tool Is Used

| Layer | Technology | Purpose |
|---|---|---|
| **Frontend Framework** | React 19 + TypeScript + Vite 8 | Fast, strictly typed SPA with route code splitting (`React.lazy`) |
| **Styling & UI** | Tailwind CSS v4 + shadcn/ui + Lucide Icons | Accessible charcoal/emerald responsive design system |
| **Routing & Data** | React Router + TanStack Query | SPA routing, caching, optimistic retries, abort signals |
| **Forms & Validation** | React Hook Form + Zod | Strict client-side schema validation aligned with backend |
| **Backend API** | Python 3.13 + `uv` + FastAPI + Pydantic v2 | Async REST API with `extra="forbid"` anti-tampering validation |
| **ORM & Migrations** | SQLAlchemy 2.x Async + Alembic + `psycopg 3` | Single source of truth for schema migrations + parameterized SQL |
| **Database** | Hosted Supabase PostgreSQL 17 | Managed Postgres (TLS), Row-Level Security (RLS) on all 15 tables, built-in GIN FTS |
| **Authentication** | Supabase Auth + `joserfc` (JWKS) | Pre-created admin/staff email/password accounts; asymmetric `ES256`/`RS256`/`EdDSA` JWT verification |
| **Image Storage** | Pluggable Adapter (`local` DEV / Supabase Storage PROD) | Private `product-images` bucket streamed via FastAPI UUID endpoint (`nosniff`, magic-byte verified) |
| **AI / Search** | Built-in Engine + PostgreSQL `tsvector` FTS | ₹0 cost internal assistant, reports, ref/phone search & editable SOP knowledge base |
| **Testing & QA** | `pytest` + `httpx` + `respx` + `ruff` + `mypy --strict` + Vitest + RTL | Unit, security, E2E lifecycle, lint, strict types & audit checks |
| **Hosting & CI** | GitHub Actions + Render (Docker) + Cloudflare Pages | Automated CI, free-tier API hosting (`render.yaml`), global CDN with `_headers` CSP/HSTS |

---

## Database Schema (15 Tables — All With PostgreSQL RLS Enabled)

| Alembic Revision | Tables |
|---|---|
| `8776604d31fd` | `profiles`, `user_roles`, `audit_logs` |
| `33d4afd39a45` | `categories`, `products`, `product_images`, `inventory_movements` |
| `cae77a4c2695` | `repair_requests`, `repair_status_history`, `cctv_requests`, `quotations`, `guest_orders`, `outbox_events` |
| `7bb3d37be684` | `knowledge_documents` (with functional GIN `tsvector` index `ix_knowledge_documents_fts`) |
| `4f652ead7d1a` | `business_settings` (singleton `id = 1`, 16-hr default, GPay-only) + GPay verification columns on `guest_orders` |

Every table enforces `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` so Supabase's public anon key cannot access application data directly.

---

## Repository Structure

```text
hi-tech-solutions/
├── backend/
│   ├── alembic/                # 5 Alembic migrations (15 RLS-enabled tables)
│   ├── app/
│   │   ├── core/               # config, db, errors, logging, rate_limit, security (JWKS)
│   │   ├── modules/
│   │   │   ├── assistant/      # ADMIN-only internal assistant + FTS knowledge base
│   │   │   ├── auth/           # profiles, user_roles, audit_logs, RBAC & /admin/users
│   │   │   ├── catalog/        # categories, products, magic-byte + Supabase Storage adapter
│   │   │   ├── health/         # /health & /ready
│   │   │   ├── services/       # repairs, CCTV, quotations, guest_orders, GPay verify, outbox
│   │   │   └── settings/       # dynamic business_settings (16-hr default, GPay-only)
│   │   ├── scripts/            # check_db.py, grant_admin.py
│   │   └── main.py             # FastAPI app factory
│   ├── media/products/         # Local dev image uploads (gitignored)
│   └── tests/                  # unit/, security/, and e2e/ suites
├── frontend/
│   ├── public/                 # Circular HT brand logo, _headers (CSP/HSTS), _redirects
│   └── src/
│       ├── app/                # lazy-routes.tsx (code splitting) & router.tsx
│       ├── components/         # BrandLogo, layout, shadcn/ui primitives
│       └── features/           # admin, auth, catalog, services, settings
├── docs/                       # ARCHITECTURE, DECISIONS, TEST-CASES, PHASE-10-DEPLOYMENT-GUIDE, ROADMAP, SECURITY
├── render.yaml                 # Render Docker Blueprint for FastAPI backend
└── .github/workflows/ci.yml    # GitHub Actions CI pipeline
```

---

## Application Routes & API Summary

### Frontend Routes
- **Public:** `/`, `/shop`, `/categories/:slug`, `/shop/:slug`, `/services`, `/book-service`, `/request-quotation`, `/track`, `/about`, `/contact`, `/faq`, `/privacy`, `/terms`
- **Admin / Staff:** `/admin/login`, `/admin/forgot-password`, `/reset-password`, `/admin`, `/admin/operations` (`STAFF`/`ADMIN`), `/admin/products` (`ADMIN`), `/admin/assistant` (`ADMIN`), `/admin/settings` (`ADMIN`), `/admin/users` (`ADMIN`)

### Key Backend Endpoints (`/api/v1`)
- **Health:** `GET /health`, `GET /ready` (rate-limit exempt)
- **Settings:** `GET /public/settings` · `GET/PATCH /admin/settings` (`ADMIN`, audited)
- **Auth & RBAC:** `GET /auth/me` · `GET /admin/users`, `POST/DELETE /admin/users/{id}/roles`, `GET /admin/audit-logs` (`ADMIN`, anti-lockout, audited)
- **Catalog:** `GET /categories`, `GET /products`, `GET /products/{slug}`, `GET /products/{id}/availability`, `GET /catalog/images/{id}` · `ADMIN` CRUD + `/admin/inventory/adjustments` + `/admin/products/{id}/images`
- **Guest Services:** `POST /repairs`, `POST /cctv-requests`, `POST /orders/guest`, `POST /track`, `POST /quotations/{id}/accept`
- **Staff Ops:** `GET/PATCH /staff/repairs...`, `GET/PATCH /staff/cctv-requests...`, `POST .../quotation`, `GET/PATCH /staff/orders...`, `PATCH /staff/orders/{id}/payment` (`STAFF`/`ADMIN`, audited)
- **Assistant:** `GET /admin/assistant/overview`, `POST /admin/assistant/query`, `GET/POST/PATCH/DELETE /admin/assistant/knowledge...` (`ADMIN`)

---

## Security & Rate Limiting Highlights

- **Audited clean:** `pip-audit` (**0 vulns**), `npm audit --omit=dev` (**0 vulns**), Git secret scan (**clean**), **15/15 tables with RLS enabled**.
- **Sliding-window rate limits** (`backend/app/core/rate_limit.py`, memory-bounded `max_keys=10_000`, ignores spoofed `X-Forwarded-For`):
  - `POST /api/v1/track`: **15/min/IP**
  - Guest submissions (`/repairs`, `/cctv-requests`, `/orders/guest`, `/quotations/*/accept`): **10/min/IP**
  - `POST /api/v1/admin/assistant/query`: **40/min/IP**
  - Admin/Staff writes (`/admin/*`, `/staff/*`): **60/min/IP**
  - Public catalog & settings GETs: **120/min/IP** · Default: **180/min/IP** (`/health` & `/ready` exempt)
- **Production hardening:** `/docs`, `/redoc`, `/openapi.json` return `404` when `APP_ENV=production`; HTTPS-only CORS allowlist; HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/api/*`, and strict CSP in `frontend/public/_headers`.
- **Input & upload safety:** `extra="forbid"` rejects client-supplied totals/payment statuses; server computes integer paise totals; magic-byte validation blocks SVG/HTML/executables (JPEG/PNG/WebP ≤5 MB); UUID filenames prevent path traversal.

---

## Local Setup & Commands

1. Copy `.env` templates (never commit real `.env` files):
   ```powershell
   Copy-Item backend\.env.example backend\.env
   Copy-Item frontend\.env.example frontend\.env
   ```
2. Fill DEV Supabase values (`DATABASE_URL` with `sslmode=require`, `SUPABASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` — **never** `sb_secret_...` in frontend).
3. Migrate & bootstrap admin:
   ```powershell
   cd backend
   .venv\Scripts\python.exe -m app.scripts.check_db
   .venv\Scripts\alembic.exe upgrade head
   .venv\Scripts\python.exe -m app.scripts.grant_admin --user-id <UUID> --email <EMAIL> --role ADMIN
   ```
4. Run locally:
   - **Backend (Windows — uses `SelectorEventLoop` for `psycopg 3` async):**
     ```powershell
     cd backend
     .venv\Scripts\python.exe -c "import asyncio, selectors, uvicorn; config = uvicorn.Config('app.main:app', host='127.0.0.1', port=8000, reload=False); server = uvicorn.Server(config); asyncio.run(server.serve(), loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))"
     ```
   - **Frontend:**
     ```powershell
     cd frontend
     npm run dev -- --port 5173
     ```

---

## Testing & Quality Commands

Full test case catalog: [docs/TEST-CASES.md](./docs/TEST-CASES.md).

```powershell
# Backend (unit, security, E2E lifecycle, lint, strict types, audit)
cd backend
.venv\Scripts\ruff.exe format --check .
.venv\Scripts\ruff.exe check .
.venv\Scripts\mypy.exe app
.venv\Scripts\pytest.exe --cov=app --cov-report=term-missing
.venv\Scripts\pip-audit.exe --desc off

# Frontend (lint, typecheck, unit + E2E flow tests, build, audit)
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
npm audit --omit=dev
```

---

## Direct Production Deployment (DEV → PROD, Free Tier)

Since UAT is skipped, **DEV + PROD** fit within Supabase's **2 active free projects** limit. Follow the full checklist in [docs/PHASE-10-DEPLOYMENT-GUIDE.md](./docs/PHASE-10-DEPLOYMENT-GUIDE.md):

1. **Supabase PROD project (`hitech-solutions-prod`):** Turn OFF public signups, create initial admin user, create private Storage bucket `product-images`, run `alembic upgrade head` & `grant_admin`.
2. **Render (Backend API):** Deploy using [render.yaml](./render.yaml) with `APP_ENV=production`, `STORAGE_BACKEND=supabase`, server-only `SUPABASE_SECRET_KEY`, HTTPS `ALLOWED_ORIGINS`.
3. **Cloudflare Pages (Frontend):** Root `frontend`, build `npm ci && npm run build`, output `dist`, public `VITE_*` vars only. Update `connect-src` in `frontend/public/_headers` with your live Render & Supabase URLs.
4. **Go-Live Configuration:** Sign in at `https://<your-domain>/admin/login`, fill real phone/address/16-hr schedule/GPay UPI/legal text in **`/admin/settings`**, and execute `TC-MAN-01` through `TC-MAN-09` from [docs/TEST-CASES.md](./docs/TEST-CASES.md).

## Honest Data Policy

No phone numbers, addresses, GSTINs, prices, stock counts, warranties, or legal policies are fabricated anywhere in the repository. Unset values display honest placeholders until entered by the owner in `/admin/settings`.
