# HI-Tech Solutions

Full-stack business website, product catalog, mobile/laptop repair booking, CCTV installation & quotation system, guest order tracking, dynamic business/GPay settings, and an internal zero-external-API admin assistant for **HI-Tech Solutions** (India).

> **Source of truth:** See [HI-Tech-Solutions-Project-Instructions-UPDATED.md](./HI-Tech-Solutions-Project-Instructions-UPDATED.md) and [docs/DECISIONS.md](./docs/DECISIONS.md).

---

## Architecture & Operating Model

- **Public Customers (No Login Required):** Browse products & services, inspect live stock/pricing, submit **repair requests**, **CCTV quotation requests**, and **product orders** with a mandatory **2-step Review & Confirm** flow (`confirmed: true`), and track status or accept quotations at `/track` using their reference number + phone number.
- **Admin & Staff Only Login (`/admin/login`):** Pre-created Supabase Auth email/password accounts only (public signups disabled in Supabase; no Google OAuth; no Phone OTP). FastAPI verifies JWT/JWKS cryptographically and **denies by default** unless the user has an active `ADMIN` or `STAFF` role in PostgreSQL (`user_roles`). Includes a **30-minute idle session timeout** and automatic redirect on token expiry.
- **Dynamic Business Settings & 16-Hour Schedule (`/admin/settings`):** Phone number, WhatsApp override, email, address, HTTPS map URL, service area, **16-hour working hours default**, About text, GSTIN, Warranty, Privacy Notice, and Terms are stored in PostgreSQL (`business_settings`) and rendered live across `/contact`, `/about`, `/privacy`, `/terms`, footer, order confirmation, and order tracking.
- **GPay-Only Payments (Dynamic Number, Manual Verification):** Payments are accepted **exclusively via Google Pay (GPay)**. The GPay number dynamically falls back to the business mobile number (or a dedicated override / optional UPI ID in `/admin/settings`). Every guest order starts as `payment_method = "GPAY"`, `payment_status = "PENDING_VERIFICATION"`. Clients can **never** mark orders paid — staff/admin manually verify payments with an optional UTR reference in `/admin/operations` (audit-logged).
- **100% Free-Tier Built-In Admin Assistant (`/admin/assistant`):** Zero external LLM APIs, zero data egress, zero API cost. Combines deterministic parameterized SQLAlchemy reports, exact reference & 10-digit phone lookup, verified operations playbooks, and an **admin-editable Knowledge Base** backed by **PostgreSQL Full-Text Search** (`tsvector` + GIN index) with `ILIKE` fallback.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS v4, shadcn/ui, React Router, TanStack Query, React Hook Form, Zod |
| **Backend** | Python 3.13, `uv`, FastAPI, Pydantic v2, SQLAlchemy 2.x async, Alembic, `psycopg 3`, `joserfc` |
| **Database & Auth** | Hosted Supabase PostgreSQL 17 (TLS `sslmode=require`, Alembic-managed schema, **RLS enabled on all 15 app tables**) + Supabase Auth (admin/staff only) |
| **Security & Free-Tier Ops** | In-memory sliding-window rate limiter, strict CORS allowlist, security headers + CSP (`_headers`), magic-byte image validation, immutable audit log |
| **Hosting / CI** | GitHub Actions (`.github/workflows/ci.yml`), Cloudflare Pages (`frontend/public/_headers`, `_redirects`), Render (`backend/Dockerfile`) |

---

## Repository Structure

```text
hi-tech-solutions/
├── backend/
│   ├── alembic/                # Single source of truth for DB migrations (5 migrations, 15 RLS tables)
│   ├── app/
│   │   ├── core/               # config, db, errors, logging, rate_limit, security (JWKS)
│   │   ├── modules/
│   │   │   ├── assistant/      # ADMIN-only built-in assistant + FTS knowledge_documents
│   │   │   ├── auth/           # profiles, user_roles, audit_logs, RBAC deps & admin routes
│   │   │   ├── catalog/        # categories, products, images (magic-byte), inventory ledger
│   │   │   ├── health/         # /health & /ready
│   │   │   ├── services/       # repairs, CCTV, quotations, guest_orders, GPay verification, outbox
│   │   │   └── settings/       # dynamic business_settings singleton (16-hr hours, GPay-only)
│   │   ├── scripts/            # check_db.py, grant_admin.py
│   │   └── main.py             # FastAPI app factory
│   ├── media/products/         # Local dev image uploads (gitignored; swap to Supabase Storage in PROD)
│   └── tests/                  # Unit & security tests (pytest)
├── frontend/
│   ├── public/
│   │   ├── brand/              # Owner-provided circular HT emblem PNGs
│   │   ├── _headers            # Cloudflare Pages security headers (CSP, HSTS, X-Frame-Options)
│   │   └── _redirects          # Cloudflare Pages SPA rewrite
│   └── src/
│       ├── app/                # Router & providers
│       ├── components/layout/  # BrandLogo, MainLayout, SiteHeader, SiteFooter
│       ├── components/ui/      # shadcn/ui primitives
│       └── features/
│           ├── admin/          # AdminAssistantPage (Reports + Search + Knowledge Base)
│           ├── auth/           # AdminLoginPage, Forgot/Reset Password, ProtectedRoute, AdminDashboardPage
│           ├── catalog/        # ShopPage, ProductDetailPage (2-step GPay order), AdminProductsPage
│           ├── services/       # BookRepairPage, RequestQuotationPage, TrackRequestPage, StaffOperationsPage
│           └── settings/       # settings-api, AdminSettingsPage, DynamicPublicPages (Contact/About/Privacy/Terms)
├── docs/                       # ARCHITECTURE, DECISIONS, PROJECT-PROGRESS, ROADMAP, SECURITY, setup guides
└── .github/workflows/ci.yml    # Automated CI checks
```

---

## Database Schema (15 Tables, All With PostgreSQL RLS Enabled)

| Migration | Tables Created |
|---|---|
| `8776604d31fd` | `profiles`, `user_roles`, `audit_logs` |
| `33d4afd39a45` | `categories`, `products`, `product_images`, `inventory_movements` |
| `cae77a4c2695` | `repair_requests`, `repair_status_history`, `cctv_requests`, `quotations`, `guest_orders`, `outbox_events` |
| `7bb3d37be684` | `knowledge_documents` (plus functional GIN `tsvector` index `ix_knowledge_documents_fts`) |
| `4f652ead7d1a` | `business_settings` (singleton `id = 1`, 16-hr default, GPay-only) + GPay columns on `guest_orders` |

> **Important:** Every table has `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` enabled so the public Supabase PostgREST anon key cannot read or write application data directly. All access goes through FastAPI.

---

## Key Frontend Routes

| Route | Access | Purpose |
|---|---|---|
| `/` | Public | Brand hero, services summary, live featured products |
| `/shop`, `/categories/:slug` | Public | Filterable catalog with live stock badges |
| `/shop/:slug` | Public | Product detail + **2-step Review & Confirm guest order** + dynamic **GPay** payment panel |
| `/services`, `/services/:serviceSlug` | Public | Mobile/laptop repair & CCTV service overview |
| `/book-service` | Public | 2-step Review & Confirm guest repair booking |
| `/request-quotation` | Public | 2-step Review & Confirm guest CCTV inquiry |
| `/track` | Public | Track `HT-REP-` / `HT-CCTV-` / `HT-ORD-` by ref + phone; GPay status & quotation acceptance |
| `/about`, `/contact`, `/privacy`, `/terms` | Public | Live content driven by `business_settings` |
| `/admin/login`, `/admin/forgot-password`, `/reset-password` | Pre-created Staff/Admin | Email/password login with 30-min idle timeout |
| `/admin` | `ADMIN` / `STAFF` | Role-verified dashboard |
| `/admin/products` | `ADMIN` | Category/product CRUD, stock adjustments, magic-byte image upload/delete |
| `/admin/operations` | `ADMIN` / `STAFF` | Repair status updates, CCTV quotations, guest order status & **GPay UTR verification** |
| `/admin/assistant` | `ADMIN` | Internal DB reports, ref/phone/keyword lookup, playbooks & FTS Knowledge Base CRUD |
| `/admin/settings` | `ADMIN` | Dynamic phone, WhatsApp, email, address, HTTPS map URL, 16-hr schedule, GPay UPI, legal copy |
| `/admin/users` | `ADMIN` | Grant/revoke `ADMIN` & `STAFF` roles (anti-lockout) and browse immutable `audit_logs` |

---

## Key Backend API Endpoints (`/api/v1`)

| Group | Method & Path | Auth | Notes |
|---|---|---|---|
| **Health** | `GET /health`, `GET /ready` | Public | Rate-limit exempt |
| **Settings** | `GET /public/settings` | Public | Dynamic contact, 16-hr hours, GPay number/UPI, policies |
| | `GET /admin/settings`, `PATCH /admin/settings` | `ADMIN` | Audited, `extra="forbid"`, HTTPS map URL & phone/UPI validation |
| **Auth / RBAC** | `GET /auth/me` | Valid JWT + role | Returns active `ADMIN`/`STAFF` profile or `403` |
| | `GET /admin/users`, `POST/DELETE /admin/users/{id}/roles`, `GET /admin/audit-logs` | `ADMIN` | Anti-lockout on last active `ADMIN`, audited |
| **Catalog** | `GET /categories`, `GET /products`, `GET /products/{slug}`, `GET /products/{id}/availability`, `GET /catalog/images/{id}` | Public | `nosniff` image streaming by UUID |
| | `POST/PATCH/DELETE /admin/products...`, `POST /admin/categories`, `POST /admin/inventory/adjustments`, `POST/DELETE /admin/products/{id}/images...` | `ADMIN` | Row-locked stock ledger, JPEG/PNG/WebP magic-byte ≤5 MB |
| **Guest Services** | `POST /repairs`, `POST /cctv-requests`, `POST /orders/guest`, `POST /track`, `POST /quotations/{id}/accept` | Public | `confirmed: true`, server-calculated totals, `idempotency_key`, constant-time phone match |
| **Staff Ops** | `GET /staff/repairs`, `PATCH /staff/repairs/{id}/status` | `STAFF`/`ADMIN` | Strict state machine + public/internal notes |
| | `GET /staff/cctv-requests`, `PATCH /staff/cctv-requests/{id}/status`, `POST /staff/cctv-requests/{id}/quotation` | `STAFF`/`ADMIN` | Server-calculated quotation totals |
| | `GET /staff/orders`, `PATCH /staff/orders/{id}/status`, `PATCH /staff/orders/{id}/payment` | `STAFF`/`ADMIN` | Manual GPay verification (`PENDING_VERIFICATION` / `VERIFIED` / `FAILED` / `REFUNDED`) + optional UTR, audited |
| **Assistant** | `GET /admin/assistant/overview`, `POST /admin/assistant/query` | `ADMIN` | Zero external APIs; live DB + ref/phone/FTS lookup |
| | `GET/POST/PATCH/DELETE /admin/assistant/knowledge...` | `ADMIN` | Auto-indexed PostgreSQL GIN `tsvector` knowledge base |

---

## Local Setup & Environment Variables

1. Copy environment templates (never commit real `.env` files):
   ```powershell
   Copy-Item backend\.env.example backend\.env
   Copy-Item frontend\.env.example frontend\.env
   ```
2. Fill in your **DEV** Supabase credentials:
   - **`backend/.env`**: `DATABASE_URL` (`postgresql+psycopg://...pooler...?sslmode=require`, URL-encode special password characters), `SUPABASE_URL`, `ALLOWED_ORIGINS=http://localhost:5173`. Do **not** place `SUPABASE_SECRET_KEY` unless actually needed.
   - **`frontend/.env`**: `VITE_APP_ENV=development`, `VITE_API_BASE_URL=http://localhost:8000/api/v1`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` (`sb_publishable_...` only — **never** `sb_secret_...`).
3. Verify DB connectivity and apply migrations:
   ```powershell
   cd backend
   .venv\Scripts\python.exe -m app.scripts.check_db
   .venv\Scripts\alembic.exe upgrade head
   .venv\Scripts\alembic.exe check
   ```
4. Bootstrap the first `ADMIN` user (after creating the user in Supabase Auth → Users with public signups disabled):
   ```powershell
   cd backend
   .venv\Scripts\python.exe -m app.scripts.grant_admin --user-id <SUPABASE_USER_UUID> --email <ADMIN_EMAIL> --role ADMIN
   ```
5. Run locally:
   - **Backend (Windows — must use `SelectorEventLoop` for `psycopg 3` async):**
     ```powershell
     cd backend
     .venv\Scripts\python.exe -c "import asyncio, selectors, uvicorn; config = uvicorn.Config('app.main:app', host='127.0.0.1', port=8000, reload=False); server = uvicorn.Server(config); asyncio.run(server.serve(), loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))"
     ```
   - **Frontend:**
     ```powershell
     cd frontend
     npm run dev -- --port 5173
     ```
   - Open `http://localhost:5173` (public site) or `http://localhost:5173/admin/login` (admin console).

---

## Security & Rate Limiting Baseline

- **Sliding-window rate limiter (`backend/app/core/rate_limit.py`, memory-bounded `max_keys=10_000`):**
  - `POST /api/v1/track`: **15 req/min/IP**
  - Guest submissions (`/repairs`, `/cctv-requests`, `/orders/guest`, `/quotations/*/accept`): **10 req/min/IP**
  - `POST /api/v1/admin/assistant/query`: **40 req/min/IP**
  - Admin/Staff writes (`POST`/`PATCH`/`PUT`/`DELETE` on `/admin/*` & `/staff/*`): **60 req/min/IP**
  - Public catalog & settings GETs: **120 req/min/IP**; default: **180 req/min/IP** (`/health` & `/ready` exempt)
  - Returns `429 RATE_LIMITED` + `Retry-After`; ignores spoofed `X-Forwarded-For`.
- **Auth & RBAC:** Asymmetric JWKS verification (`ES256`/`RS256`/`EdDSA`), deny-by-default PostgreSQL role lookup, anti-lockout on last active `ADMIN`, 30-min idle timeout on frontend.
- **Data Integrity & Uploads:** `extra="forbid"` on request schemas, server-calculated integer paise pricing, idempotency keys, row-locked inventory reservation, constant-time phone comparison on `/track`, magic-byte image validation (blocks SVG/HTML/executables, ≤5 MB, UUID filenames, `nosniff`).
- **Headers & Deployment Hardening:** FastAPI enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/api/*`, and HSTS in `uat`/`production`. Cloudflare Pages adds strict CSP, HSTS, and SPA routing via `frontend/public/_headers` and `frontend/public/_redirects`.

---

## Verification & Testing Commands

```powershell
# Backend
cd backend
.venv\Scripts\ruff.exe format --check .
.venv\Scripts\ruff.exe check .
.venv\Scripts\mypy.exe app
.venv\Scripts\pytest.exe --cov=app --cov-report=term-missing

# Frontend
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

---

## Pre-Production Deployment Checklist

- [ ] Create separate **UAT** and **PROD** Supabase projects (never share DEV credentials) — see [docs/PHASE-10-DEPLOYMENT-GUIDE.md](./docs/PHASE-10-DEPLOYMENT-GUIDE.md).
- [ ] Disable public signups in Supabase Auth; set Site URL and `/reset-password` redirect URL for each environment.
- [ ] Create private `product-images` bucket in Supabase Storage and set `STORAGE_BACKEND=supabase` + server-only `SUPABASE_SECRET_KEY` on Render (local `backend/media/products/` remains the DEV default).
- [ ] Configure `business_settings` in `/admin/settings` (real phone, address, exact 16-hr window, GPay number/UPI, GST, approved Privacy Notice & Terms) and enable `is_approved_for_public`.
- [ ] Remove unused `SUPABASE_SECRET_KEY` from local `backend/.env` if not required and rotate any key ever pasted outside `.env`.
- [ ] Deploy backend with [render.yaml](./render.yaml) and frontend to Cloudflare Pages; review CSP `connect-src` in `frontend/public/_headers` for the production API and Supabase URLs.
- [ ] Verify automated PostgreSQL backups and run `pip-audit` + `npm audit` before launch.

## Honest Data Policy

No phone numbers, addresses, GSTINs, prices, stock counts, warranties, or legal policies are fabricated anywhere in the repository. Unset values display clear placeholders until configured by the owner in `/admin/settings`.
