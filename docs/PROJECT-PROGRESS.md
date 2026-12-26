# Project Progress Tracker — HI-Tech Solutions

Last updated: **2026-12-23**
Primary source of truth: [HI-Tech-Solutions-Project-Instructions-UPDATED.md](../HI-Tech-Solutions-Project-Instructions-UPDATED.md)

## Quick Status

- **Last Completed Phase:** **Phase 10 — PRODUCTION LIVE & VERIFIED** (`https://hi-tech-solutions.hitech-tvm.workers.dev` ↔ `https://hitech-solutions-api.onrender.com` ↔ Supabase PostgreSQL 17).
- **Next Incomplete Phase:** **Phase 11 — Owner Go-Live Settings & Iteration** (enter real phone/address/16-hr window/GPay UPI in `/admin/settings`, upload initial products, run `TC-MAN-03`–`TC-MAN-09`).
- **No external AI keys or `pgvector` cost required.**

---

## Checkpoint Log

### 2026-12-26 — Image Speed/Caching Fix, Server WebP Optimization, Keep-Alive Retry & Bulk Catalog Tools
- **Fixed critical image cache bug** in `backend/app/main.py`: global middleware previously overwrote `Cache-Control: public, max-age=31536000, immutable` on `/api/v1/catalog/images/{id}` with `no-store`. Images now carry immutable cache headers, `ETag` / `304 Not Modified`, and `?v={size_bytes}` cache-busting so Cloudflare CDN and browsers cache photos instead of re-downloading 4 MB JPEGs on every view.
- **Added bounded in-memory LRU cache (24 MB cap)** and **server-side Pillow WebP optimization** (`optimize_image_bytes`: EXIF auto-rotate, max 1200px longest side, WebP q=78, `Image.MAX_IMAGE_PIXELS` bomb guard) in `backend/app/modules/catalog/uploads.py`, plus `POST /api/v1/admin/products/optimize-images` (`require_admin`, batched & audited) and an **`Optimize Large Photos (N)`** button in `/admin/products` so the owner can shrink all 68 existing live photos (275.6 MB) directly on Render Free with zero CLI/secret copying. (`backend/app/scripts/optimize_images.py` is also available for local runs.)
- **Improved frontend image loading** (`ShopPage.tsx`, `ProductDetailPage.tsx`, `HomePage.tsx`): added `width`/`height`, `decoding="async"`, `fetchPriority="high"` on LCP images, eager load for above-the-fold shop cards, and lazy loading below the fold; removed remaining database wording on `ShopPage.tsx`.
- **Hardened `.github/workflows/keep-alive.yml`** (fixed `exit code 22` transient failure): warms `/api/v1/health` first, retries `/api/v1/ready` up to 5 times, and prints HTTP status & response body clearly on failure.
- **Completed 4-in-1 Bulk Product & Image Tools** (`/admin/products`): **Download CSV Template + Bulk Import CSV** (preview table, red per-row errors, auto-SKU), **Duplicate Product** (optional photo copy), **Missing Photos (N)** filter, and **automatic client-side image compression** (`image-compress.ts`).
- Verified: backend `ruff`, `mypy --strict` (47 files), **66/66 pytest passed**; frontend `eslint`, `tsc -b --noEmit`, **25/25 Vitest passed**, `vite build` clean.

### 2026-12-24 — Admin Reports & CSV Exports Dashboard + Daily DB Keep-Alive
- Added `ADMIN`-only reporting module (`backend/app/modules/reports/`): `GET /api/v1/admin/reports/summary` (KPIs, top purchased products, recent orders) + 4 formula-safe UTF-8-BOM CSV exports (`orders.csv`, `customers.csv`, `repairs.csv`, `cctv.csv`) with `CWE-1236` neutralization, `nosniff`, `no-store`, and audit logging.
- Built `/admin/reports` (`frontend/src/features/reports/reports-api.ts` + `AdminReportsPage.tsx`) with date/payment filters, KPI cards, one-click Excel/CSV downloads, top products table, and recent customer orders table; linked from `AdminDashboardPage.tsx`.
- Added `.github/workflows/keep-alive.yml` (once-daily `/api/v1/ready` ping, ~30 min/mo) to prevent Supabase 7-day inactivity pause; documented free external UptimeRobot / cron-job.org ping for Render's 15-min free-tier sleep.
- Removed remaining API/DB/developer wording across public & admin UI (`8b3d8ab`, `5f62c54`, `aa3a0b3`) and added modern compositor-only animations (`dec5593`).

### 2026-12-24 — Production Domain Renamed, Owner Contact Info Saved & Storage Key Fix
- Renamed Cloudflare Workers subdomain to `https://hi-tech-solutions.hitech-tvm.workers.dev` (frontend `200`, SPA `/admin/login` `200`, Render CORS `200` for `hitech-tvm` and `400` for old `jackjagadeesh539`).
- Fixed Supabase Storage `sb_secret_` header handling in `backend/app/modules/catalog/uploads.py` (`apikey` header only, never `Authorization: Bearer` for non-JWT secret keys) + added safe status/error diagnostic logging (`8e7251e`).
- Saved owner-verified `business_settings` (`HI-TECH IT SOLUTIONS`, `9150262653`, `prm.hitechmobileservice@gmail.com`, Mangalam - 606752, Tiruvannamalai; audit-logged) and granted `ADMIN` role to `prm.hitechmobileservice@gmail.com` (`4ba1d6b0-0fb8-4c0c-8d22-420902ab858c`).

### 2026-12-24 — PRODUCTION LIVE & VERIFIED (Cloudflare Workers Static Assets + Render + Supabase)
- Deployed frontend at `https://hi-tech-solutions.jackjagadeesh539.workers.dev` (`wrangler.jsonc` SPA mode; removed conflicting `_redirects`).
- Deployed FastAPI backend at `https://hitech-solutions-api.onrender.com` (`Dockerfile` invokes `/app/.venv/bin/uvicorn` directly to avoid non-root `uv` cache error).
- Live HTTPS verification: `/` `200`, `/admin/login` SPA `200`, `/api/v1/health` `200`, `/api/v1/ready` `200 (database: ok)`, `/api/v1/public/settings` `200 (GPAY, 16-hr default)`, `/docs` `404`, unauth `/api/v1/admin/users` `401`, CORS allows exact Cloudflare origin (`200`) and rejects `evil.example.com` (`400`).
- Tightened `frontend/public/_headers` CSP `connect-src` from `https://*.onrender.com` to exact `https://hitech-solutions-api.onrender.com`.

### 2026-12-23 — Full Security Audit, E2E Testing, Master Test Cases & Direct-to-PROD README
- Verified zero vulnerabilities via `pip-audit` (backend) and `npm audit --omit=dev` (frontend); verified zero tracked secrets / secret patterns and **15/15 Alembic migrations enable PostgreSQL RLS**.
- Added backend E2E security & lifecycle suite (`backend/tests/e2e/test_full_lifecycle.py`): production hardening (`docs`/`redoc`/`openapi` → `404`, HSTS, strict HTTPS CORS, security headers), 22-route unauth `401` matrix, 10-route `STAFF` `403` matrix, guest tampering/unconfirmed `422`, and `413` body limit.
- Added frontend E2E flow tests (`frontend/src/features/services/guest-flows.test.tsx`, `frontend/src/features/settings/DynamicPublicPages.test.tsx`).
- Created `docs/TEST-CASES.md` (`TC-001`..`TC-045` + `TC-MAN-01`..`TC-MAN-09`), updated `README.md` with full technology stack table, architecture diagram, test suite guide, and direct DEV → PROD launch instructions, and aligned `docs/PHASE-10-DEPLOYMENT-GUIDE.md` and `docs/ROADMAP.md` to direct PROD (skipping UAT).

### 2026-12-23 — Pre-UAT Readiness Bundle (Storage Adapter, Users/Audit UI, Code Splitting, Render Blueprint)
- Added pluggable `STORAGE_BACKEND` (`local` default for DEV, `supabase` for UAT/PROD) and `STORAGE_BUCKET_PRODUCTS` (`product-images`) in `backend/app/core/config.py` and `backend/app/modules/catalog/uploads.py`, keeping the bucket private (`supabase://` prefix streamed via FastAPI `GET /api/v1/catalog/images/{id}` with `nosniff`). Added `respx` unit tests in `backend/tests/unit/test_catalog.py`.
- Added `/admin/users` (`frontend/src/features/auth/admin-users-api.ts` + `AdminUsersPage.tsx`) for `ADMIN`/`STAFF` role grant/revoke (with mandatory audit reason and server anti-lockout) and paginated `audit_logs` inspection; linked from `AdminDashboardPage.tsx`.
- Converted secondary public and admin routes in `frontend/src/app/router.tsx` to `React.lazy` + `<Suspense>` to keep the initial mobile bundle small and eliminate the Vite chunk warning.
- Mocked `@/lib/supabase` in `AdminLoginPage.test.tsx` to keep tests deterministic/offline and eliminate the React `act(...)` warning.
- Created `render.yaml` and `docs/PHASE-10-DEPLOYMENT-GUIDE.md`; updated `backend/.env.example`, `README.md`, `docs/DECISIONS.md` (`DEC-017`), `docs/ROADMAP.md`, and `docs/PROJECT-PROGRESS.md`. Contact/GPay details intentionally deferred until UAT/PROD per owner.

### 2026-12-23 — Dynamic Business Settings, 16-Hr Hours, GPay-Only Payments, Hardening & README
- Added `business_settings` singleton (`id=1`, `working_hours` 16-hr default, `payment_method_only="GPAY"`, `effective_whatsapp` & `effective_gpay_number` falling back to `phone`, RLS enabled) and GPay verification fields (`payment_method`, `payment_status`, `gpay_utr`, `payment_verified_at`, `payment_verified_by`) on `guest_orders` via Alembic migration **`4f652ead7d1a`** (now **15/15 app tables** with RLS enabled, `alembic check` clean).
- Backend API: `GET /api/v1/public/settings`, `GET/PATCH /api/v1/admin/settings` (`require_admin`, audited, strict `https://` map URL / phone / UPI regex / `extra="forbid"`), and `PATCH /api/v1/staff/orders/{id}/payment` (`require_staff_or_admin`, audited).
- Tightened `backend/app/core/rate_limit.py` with `admin_write` (**60 req/min/IP**) on `/api/v1/admin/*` and `/api/v1/staff/*` writes; added `backend/tests/security/test_settings_and_gpay.py` (**54/54 backend tests passed**, `ruff` & `mypy --strict` clean on 43 files).
- Frontend: added `settings-api.ts` (+ unit tests), `AdminSettingsPage.tsx` (`/admin/settings`), `DynamicPublicPages.tsx` (`/contact`, `/about`, `/privacy`, `/terms`), dynamic `SiteFooter.tsx`, GPay-only payment card on confirmed `ProductDetailPage.tsx` orders and `TrackRequestPage.tsx`, manual **Verify GPay** dialog on `StaffOperationsPage.tsx`, dashboard card on `AdminDashboardPage.tsx`, and Cloudflare Pages `_headers` (CSP/HSTS) + `_redirects`.
- Rewrote `README.md` end-to-end and updated `docs/DECISIONS.md` (`DEC-016`), `docs/ROADMAP.md`, and `docs/PROJECT-PROGRESS.md`.

### 2026-12-23 — Free-Tier Rate Limiting & Full Security Audit
- Added memory-bounded sliding-window rate limiter (`backend/app/core/rate_limit.py`, ₹0 cost, zero Redis):
  - `POST /api/v1/track`: 15 req/min/IP
  - Guest submissions (`/repairs`, `/cctv-requests`, `/orders/guest`, `/quotations/*/accept`): 10 req/min/IP
  - `POST /api/v1/admin/assistant/query`: 40 req/min/IP
  - Public catalog GETs: 120 req/min/IP; default: 180 req/min/IP (`/health` & `/ready` exempt)
  - Returns `429 RATE_LIMITED` envelope + `Retry-After` header; ignores spoofed `X-Forwarded-For`.
- Added `backend/tests/security/test_rate_limit.py`: **50/50 backend tests passed in 1.56s**, `ruff` & `mypy --strict` (39 files) clean.
- Verified live **PostgreSQL RLS enabled on 14/14 app tables** (`TABLES_WITHOUT_RLS: []`), `npm audit`: 0 vulns, `pip-audit`: 0 vulns, Git secret scan: clean.

### 2026-12-23 — Unified Smart Internal Assistant Search (100% Free Tier)
- Upgraded `backend/app/modules/assistant/service.py` so **any** natural admin query works with zero external API:
  1. Exact reference lookup (`HT-REP-...`, `HT-ORD-...`, `HT-CCTV-...`, `HT-QT-...`) with full history/quotations/details.
  2. 10-digit customer phone lookup across repairs, orders, and CCTV requests.
  3. Unified cross-table search across `knowledge_documents` (PostgreSQL FTS), `products`, `repair_requests`, `cctv_requests`, and `guest_orders` for any bare word/phrase (e.g., `"charger"`, `"samsung"`, `"warranty"`).
- Backend tests: **47/47 passed**, `ruff` & `mypy --strict` clean; backend restarted live.

### 2026-12-23 — Knowledge Base + PostgreSQL Full-Text Search (Free Tier)
- Added `knowledge_documents` table with functional PostgreSQL GIN `tsvector` index (`ix_knowledge_documents_fts`) and **RLS enabled** (Alembic migration `7bb3d37be684`).
- Added `ADMIN`-only CRUD API (`/api/v1/admin/assistant/knowledge`) with audit logging and `extra="forbid"`.
- Assistant automatically searches published `knowledge_documents` via PostgreSQL `plainto_tsquery` + `ts_rank` (+ `ILIKE` fallback) so new/edited SOPs and notes are searchable immediately at **₹0 cost**.
- Added **Knowledge Base** tab to `AdminAssistantPage.tsx` (`/admin/assistant`).

### 2026-12-23 — Phase 6 Complete (Built-in Admin-Only Internal Assistant, Zero External API)
- Updated master instructions (§23) and `docs/DECISIONS.md` (`DEC-014`): internal assistant is strictly `ADMIN`-only, zero external LLM APIs, zero data egress, zero API cost.
- Implemented `backend/app/modules/assistant/` (`GET /api/v1/admin/assistant/overview`, `POST /api/v1/admin/assistant/query` protected by `require_admin`, `extra="forbid"`).
- Deterministic parameterized SQLAlchemy reports (summary KPIs, revenue, low stock, open repairs, guest orders, CCTV inquiries, audit logs, product search) + verified playbooks (product upload, image rules, stock adjustments, repairs, CCTV quotes, admin security).
- Built `AdminAssistantPage.tsx` (`/admin/assistant`, linked from `/admin` dashboard).
- Added unit/security tests (`test_assistant.py`).

### 2026-12-23 — Phase 5 Complete (Guest Workflows, Review & Confirm, Tracking, Staff Ops & Outbox)
- Added SQLAlchemy models (`RepairRequest`, `RepairStatusHistory`, `CctvRequest`, `Quotation`, `GuestOrder`, `OutboxEvent`) with server-snapshotted pricing, `idempotency_key`, and transactional outbox.
- Enforced strict server-side state machines, `confirmed: Literal[True]` on all guest submissions, constant-time phone verification on `/track`, `extra="forbid"` (blocks client-supplied `total_paise`), row-locked inventory reservation, and `STAFF`/`ADMIN` RBAC on `/api/v1/staff/*`.
- Generated, reviewed, added **PostgreSQL RLS**, and applied Alembic migration `cae77a4c2695` to Supabase DEV PostgreSQL 17.12; `alembic check`: **No new upgrade operations detected.**
- Built frontend 2-step **Review & Confirm** flows (`BookRepairPage`, `RequestQuotationPage`, `ProductDetailPage` guest order), `TrackRequestPage` (`/track` with quotation acceptance confirmation), and `StaffOperationsPage` (`/admin/operations`).
- Backend tests: **43/43 passed**, `ruff` & `mypy --strict` (33 files) clean.

### 2026-12-23 — Phase 4 Complete (Catalog, Inventory, Image Uploads & Storefront)
- Added SQLAlchemy models (`Category`, `Product`, `ProductImage`, `InventoryMovement`) with integer `price_paise` (no floats), non-negative checks, and immutable inventory ledger.
- Added magic-byte image validation (`JPEG`/`PNG`/`WebP` only, ≤5 MB, blocks SVG/HTML/executables, UUID filenames, path-traversal protection) in `backend/app/modules/catalog/uploads.py`.
- Added public endpoints (`/api/v1/categories`, `/api/v1/products`, `/api/v1/products/{slug}`, `/api/v1/products/{id}/availability`, `/api/v1/catalog/images/{id}`) and `ADMIN`-only endpoints (`/api/v1/admin/categories`, `/api/v1/admin/products`, archive `DELETE`, row-locked `/api/v1/admin/inventory/adjustments`, multipart image upload/delete).
- Generated, reviewed, added **PostgreSQL RLS**, and applied Alembic migration `33d4afd39a45` to Supabase DEV PostgreSQL 17.12; `alembic check`: **No new upgrade operations detected.**
- Built live frontend `ShopPage` (`/shop`, `/categories/:slug`), `ProductDetailPage` (`/shop/:slug`), live Featured Products on `HomePage`, and `AdminProductsPage` (`/admin/products`) with direct product CRUD, category creation, stock adjustment dialog, and image upload/delete.
- Added backend unit/security tests (`test_catalog.py` — 38/38 passed) and frontend tests (`catalog-api.test.ts`).

### 2026-12-23 — Phase 3 Complete (Profiles, RBAC, Audit Log & Live Migration #1)
- Added SQLAlchemy models (`Profile`, `UserRole`, `AuditLog`) in `backend/app/modules/auth/models.py` (`ADMIN`/`STAFF` only; deny by default).
- Added Pydantic schemas with `extra="forbid"`, RBAC service (anti-lockout on last active `ADMIN`, redacted audit trail), FastAPI deps (`get_authorized_user`, `require_admin`, `require_staff_or_admin`), and endpoints: `GET /api/v1/auth/me`, `GET /api/v1/admin/users`, `POST/DELETE /api/v1/admin/users/{id}/roles`, `GET /api/v1/admin/audit-logs`.
- Added local bootstrap CLI `backend/app/scripts/grant_admin.py` (no HTTP self-promotion).
- Generated, reviewed, added **PostgreSQL RLS (`ENABLE ROW LEVEL SECURITY`)**, and applied Alembic migration `8776604d31fd` to hosted Supabase DEV PostgreSQL 17.12. Verified `alembic check`: **No new upgrade operations detected.**
- Connected `AdminDashboardPage.tsx` to live `GET /api/v1/auth/me` with 401 session-expiry redirect, 403 deny-by-default guidance, and loading skeleton.
- Added 8 security tests (`backend/tests/security/test_rbac.py`): backend **33/33 passed (80% coverage)**, `ruff` & `mypy --strict` (22 files) clean.

### 2026-12-23 — Architecture Pivot: Public Guest Ordering/Booking + Admin-Only Login with Session Expiry
- Updated master instructions (§22) and `docs/DECISIONS.md` (`DEC-012`) to reflect owner's new model: public customers browse, check, confirm, and submit orders/repairs/CCTV requests without accounts; only pre-created `ADMIN`/`STAFF` accounts log in at `/admin/login`.
- Removed public `/signup`, `/login`, `/auth/callback`, `/account`, `GoogleSignInButton`, and Google OAuth checklist.
- Implemented `/admin/login`, `/admin/forgot-password`, `/reset-password`, and protected `/admin` dashboard shell.
- Added 30-minute idle session timeout + JWT expiry guard in `AuthProvider.tsx` with automatic sign-out and `session_expired` banner on `/admin/login`.
- Kept public header clean (no Sign in clutter); added subtle `Admin Login` link in footer.
- Replaced Google checklist with `docs/PHASE-2-ADMIN-AUTH-SETUP.md` and updated tests (`AdminLoginPage.test.tsx`, `auth-validation.test.ts`).

### 2026-12-23 — Phase 2 Auth UX & Supabase JS Integration
- Installed `@supabase/supabase-js` in `frontend/` (0 vulnerabilities).
- Added `frontend/src/lib/supabase.ts` (PKCE flow, safe `null` fallback when unconfigured, Auth-only boundary).
- Added `frontend/src/features/auth/auth-validation.ts` (Zod schemas, `sanitizeNextPath` open-redirect guard, `toSafeAuthErrorMessage`).
- Added `auth-context.ts`, `AuthProvider.tsx` (wires `setAccessTokenProvider` to supply **only** `access_token` to FastAPI; Google OAuth scopes `openid email profile` only; no Phone OTP), `ProtectedRoute.tsx`, and `GoogleSignInButton.tsx`.
- Added pages: `LoginPage`, `SignupPage`, `ForgotPasswordPage`, `ResetPasswordPage`, `AuthCallbackPage`, `AccountPage`.
- Wired `/login`, `/signup`, `/forgot-password`, `/reset-password`, `/auth/callback`, and protected `/account` in `router.tsx`; added Sign in / Account / Sign out controls in `SiteHeader.tsx` (desktop + mobile).
- Added `auth-validation.test.ts`, `LoginPage.test.tsx`, and `docs/PHASE-2-GOOGLE-AUTH-SETUP.md`.

### 2026-12-23 — Phase 1 Complete (Supabase DEV Connected)
- Verified read-only connection to hosted Supabase PostgreSQL **17.12** via `app.scripts.check_db` (`Environment: development`, `Database: connected`, `pgvector: not enabled yet`, TLS `sslmode=require`).
- Verified `frontend/.env` contains valid public `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` (`sb_publishable_...`, **not** `sb_secret_...`).
- Caught and resolved an earlier accidental `sb_secret_...` placement in `frontend/.env` before any build, commit, or exposure; recommended rotating that secret key in Supabase as hygiene.
- Fixed Windows `psycopg 3` async event loop (`SelectorEventLoop` in `check_db.py` and `alembic/env.py`) and isolated unit tests from local `.env` (`90d04a2`).
- Confirmed both `backend/.env` and `frontend/.env` remain strictly gitignored.

### 2026-12-23 — Phase 1 Read-Only DB Verifier & Setup Checklist
- Committed owner-provided brand logo & favicon changes (`95fa645`).
- Added read-only connectivity verifier `backend/app/scripts/check_db.py` (`SELECT 1`, PostgreSQL server version, `pgvector` extension check; never prints DSN/password/host) and 2 unit tests in `backend/tests/unit/test_check_db.py`.
- Added step-by-step `docs/PHASE-1-SUPABASE-SETUP.md` checklist.
- Still blocked on owner creating `hitech-solutions-dev` in Supabase and filling ignored local `backend/.env` and `frontend/.env`.

### 2026-12-23 — Brand Logo & Favicon Integration
- Processed owner-provided hexagonal HT emblem into crisp circular PNG assets: `frontend/public/brand/logo.png` (512×512), `frontend/public/apple-touch-icon.png` (180×180), and `frontend/public/favicon.png` (64×64), removing outer corner artifacts and bottom cropped text sliver.
- Added reusable `frontend/src/components/layout/BrandLogo.tsx` and integrated across `SiteHeader.tsx` (desktop + mobile drawer), `SiteFooter.tsx`, `HomePage.tsx` hero, and `frontend/index.html` favicon/touch icon.
- Updated `src/App.test.tsx` to assert logo renders; re-verified frontend lint, typecheck, test, and build.

### 2026-12-23 — Phase 0 Cleanup & Completion
- Removed superseded backend auth packages (`authlib`, `argon2-cffi`, `argon2-cffi-bindings`, `itsdangerous`) from `backend/pyproject.toml` and `backend/uv.lock`.
- Declared `joserfc>=1.8.0` explicitly and switched `backend/pyproject.toml` to `[tool.uv] package = false` (removed unused starter `backend/src/`).
- Ran `uv lock --offline` and `uv sync --offline` cleanly (135 packages resolved; 5 uninstalled).
- Verified `ruff format --check .` (20 files), `ruff check .`, `mypy app` (strict, 13 files), and `pytest --cov=app` (23/23 passed in 0.62s, 88% coverage).
- Confirmed neither `backend/.env` nor `frontend/.env` exists locally yet (ready for owner Phase 1 setup).

### 2026-12-22 — Inspection & Phase 0 Baseline
- Read complete master instructions (748 lines).
- Initialized Git repository on branch `main`.
- Added root `.gitignore`, `.env.example`, `frontend/.env.example`, `backend/.env.example`.
- Added `CLAUDE.md`, `README.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/ARCHITECTURE.md`, `docs/SECURITY.md`.
- Fixed 4 frontend ESLint errors (scoped override for shadcn/ui primitives; refactored `useIsMobile` to `useSyncExternalStore`).
- Added frontend `typecheck`, `test`, `test:watch` scripts and Vitest setup.
- Verified frontend `lint`, `typecheck`, `test`, `build` and backend `ruff`, `mypy`.

### 2026-12-23 — Phase 0 Backend Skeleton, CI Workflow & Frontend Public Shell
- **Backend modular monolith (`backend/app/`):**
  - `app/core/config.py`: Pydantic v2 `Settings` with strict validation (no wildcard CORS, HTTPS enforced in `uat`/`production`, `postgresql+psycopg://` check, derived Supabase issuer/JWKS URLs, `AI_ENABLED=false` default, `SecretStr` wrapping).
  - `app/core/logging.py`: structured JSON logging with `request_id` correlation and secret/bearer/JWT redaction.
  - `app/core/errors.py`: standardized Section 8 error envelope (`{"error": {"code", "message", "requestId"}}`), catching `AppError`, `RequestValidationError`, `StarletteHTTPException`, and unexpected exceptions without leaking internals.
  - `app/core/db.py`: SQLAlchemy 2.x async `DatabaseManager` with lazy engine creation, deterministic naming convention, and safe `check_readiness()` (`SELECT 1`).
  - `app/core/security.py`: Supabase Auth JWT/JWKS verifier (`ES256`/`RS256`/`EdDSA` only, TTL cache + throttled rotation refresh, `iss`/`aud`/`exp`/`sub` UUID validation, fail-closed, never trusts `user_metadata` for roles) implemented with `joserfc`.
  - `app/modules/health/router.py`: `GET /api/v1/health` and honest `GET /api/v1/ready` (`503 unconfigured` when `DATABASE_URL` is absent).
  - `app/main.py`: FastAPI factory with strict CORS allowlist, security headers, HSTS in `uat`/`production`, request ID propagation, body size limit (`413`), and docs disabled in `production`.
  - Placeholder packages: `app/ai/`, `app/worker/`.
- **Migrations, container & CI:**
  - `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako` (Alembic single migration owner).
  - `backend/Dockerfile` (non-root Python 3.13 + `uv`).
  - `.github/workflows/ci.yml` (least-privilege `contents: read`; frontend & backend checks).
- **Backend tests (`backend/tests/`):**
  - Unit tests for config validation, health/readiness/CORS/headers, error envelope & log redaction, and ES256 JWT/JWKS verification (23 tests).
  - Added `[tool.ruff]`, `[tool.mypy]` (`strict = true`), and `[tool.pytest.ini_options]` to `backend/pyproject.toml`.
- **Frontend public shell (`frontend/`):**
  - Updated `index.html` SEO metadata and `src/index.css` charcoal + emerald design tokens.
  - Added `src/lib/env.ts` (Zod-validated public `VITE_*` config), `src/lib/api-client.ts` (typed fetch wrapper with Section 8 error envelope & distinct error kinds + Bearer token hook), `src/lib/query-client.ts`.
  - Added responsive accessible layout (`MainLayout`, `SiteHeader` with mobile `Sheet` drawer, `SiteFooter`, skip link) and honest routes (`/`, `/shop`, `/shop/:slug`, `/categories/:slug`, `/services`, `/services/:serviceSlug`, `/book-service`, `/request-quotation`, `/about`, `/contact`, `/faq`, `/privacy`, `/terms`, 404). Zero fabricated prices, stock, contacts, or testimonials.
  - Replaced Vite starter `App.tsx`; added `src/lib/api-client.test.ts` and updated `src/App.test.tsx`.

---

## Verified Commands & Results (2026-12-23)

| Target | Command | Result |
|---|---|---|
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **PASS** (20 files formatted) |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **PASS** (all checks passed) |
| Backend types | `.\.venv\Scripts\mypy.exe app` | **PASS** (strict; 13 source files, 0 issues) |
| Backend tests | `.\.venv\Scripts\pytest.exe --cov=app --cov-report=term-missing` | **PASS** (25/25 passed in 5.10s; **88% coverage**) |
| Frontend lint | `npm run lint` | **PASS** (0 errors, 0 warnings) |
| Frontend types | `npm run typecheck` | **PASS** |
| Frontend tests | `npm test` | **PASS** (2 files, 4/4 tests passed) |
| Frontend build | `npm run build` | **PASS** (built in 1.93s; main JS chunk 543.5 kB / 171.9 kB gzip — code-split as routes grow) |
| Not yet run | `pip-audit`, `npm audit`, `alembic upgrade head` / `alembic check` | Requires network access / Phase 1 DEV DB |

---

## Pending Approvals / Next Steps

1. **Phase 1 — Supabase DEV Setup (owner action required):**
   - Create Supabase project `hitech-solutions-dev` in an India/nearby region (e.g., Mumbai `ap-south-1`).
   - Copy `backend/.env.example` → `backend/.env` and `frontend/.env.example` → `frontend/.env`.
   - Enter `DATABASE_URL` (URL-encoded password, `postgresql+psycopg://...sslmode=require`), `SUPABASE_URL`, `VITE_SUPABASE_URL`, and `VITE_SUPABASE_PUBLISHABLE_KEY` directly into those ignored local files (**never paste secrets in chat**).
   - Notify the agent to run a read-only `SELECT 1` connectivity test via `GET /api/v1/ready`.
2. **Phase 2 — Supabase Auth (after Phase 1):**
   - Install `@supabase/supabase-js` in `frontend/`.
   - Configure Google Cloud OAuth web client (`openid`, `email`, `profile` only) and enter credentials directly into Supabase Auth → Providers → Google.
   - Build signup/login/verify/reset/Google OAuth UX in React.
