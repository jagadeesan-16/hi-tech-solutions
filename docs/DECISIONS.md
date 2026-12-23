# Architecture Decisions Log

Non-secret record of approved architecture decisions, defaults, and deferred items. Never store secrets, tokens, passwords, or customer PII here.

## Confirmed Decisions (2026-12-22)

| ID | Decision | Rationale / Scope | Status | Approved By |
|---|---|---|---|---|
| DEC-001 | **Supabase Auth replaces independent Authlib Google OIDC + Argon2/session auth** | Supabase Auth owns Google OAuth (`openid`, `email`, `profile` only), email/password with email verification, password reset, and session issuance. Do not build duplicate FastAPI auth endpoints. | Approved | Owner (master instructions §21) |
| DEC-002 | **Hosted Supabase PostgreSQL for DEV; separate UAT & PROD projects** | Local Docker PostgreSQL is optional for isolated tests only. Never share databases, keys, or OAuth clients across environments. | Approved | Owner (master instructions §21) |
| DEC-003 | **Alembic owns application schema migrations** | Single source of truth for application PostgreSQL tables. Supabase CLI may be used for project linking/platform config only; no competing schema histories. | Approved | Owner (master instructions §21) |
| DEC-004 | **FastAPI remains the trusted business API and RBAC authority** | Verifies Supabase JWT/JWKS cryptographically; derives `sub` from verified claims; resolves profile & `CUSTOMER`/`STAFF`/`ADMIN` role from application DB; enforces ownership on every service. Browser performs no privileged DB writes. | Approved | Owner (master instructions §21) |
| DEC-005 | **GitHub Actions CI/CD, Cloudflare Pages (frontend), Render (API/worker)** | Protected `main` branch; separate `uat` and `production` environments; promote exact accepted artifact from UAT to PROD. | Approved | Owner (master instructions §21) |
| DEC-006 | **Scoped ESLint override for shadcn/ui primitives** | Disabled `react-refresh/only-export-components` only for `frontend/src/components/ui/**/*.{ts,tsx}` to keep generated shadcn/ui components clean and upgradeable. | Local safe default | Engineering |
| DEC-007 | **`useIsMobile` refactored to `useSyncExternalStore`** | Resolves React Hooks `set-state-in-effect` lint error with SSR-safe snapshot and zero cascading renders. | Local safe default | Engineering |
| DEC-008 | **AI disabled by default (`AI_ENABLED=false`)** | LLM/embedding models configured via environment; no hardcoded model IDs; enabled only after Phase 6 eval and safety gates pass. | Approved | Owner (master instructions §3, §9) |
| DEC-009 | **JWT/JWKS verification via `joserfc` (already in `.venv`)** | Strictly allows asymmetric algorithms (`ES256`, `RS256`, `EdDSA`), caches JWKS with throttled rotation refresh, validates `iss`/`aud`/`exp`/`sub` UUID, and fails closed. Keeps auth offline-testable without adding network dependencies. Revisit pinning `joserfc` directly or migrating to `pyjwt[crypto]` when removing `authlib`. | Local safe default | Engineering |
| DEC-010 | **Public frontend shell uses honest placeholders** | Charcoal + emerald palette with verified contrast; zero fabricated prices, stock, contacts, warranties, or testimonials. Home displays real `GET /api/v1/health` status (gracefully `API Offline` when backend is stopped). | Local safe default | Engineering |
| DEC-011 | **Owner-provided company & website logo integrated** | Cropped the uploaded hexagonal green/black HT emblem into clean transparent circular PNGs (`frontend/public/brand/logo.png` 512px, `apple-touch-icon.png` 180px, `favicon.png` 64px) removing outer gray corner artifacts and bottom cropped text sliver. Used across header, mobile drawer, footer, hero, and browser favicon. | Approved | Owner (uploaded image 2026-12-23) |
| DEC-012 | **Public guest ordering/booking + Admin-only pre-created login with session expiry** | Supersedes customer signup and Google OAuth (DEC-001 partially superseded for login methods; Supabase Auth remains the IdP for admins). Customers browse and submit orders/repairs/CCTV requests without signing in, with a mandatory **Review & Confirm** step before submission and verified reference tracking. Only pre-created `ADMIN`/`STAFF` accounts log in via `/admin/login` (email/password only; public signups disabled in Supabase; 30-min idle session timeout + JWT expiry redirect). | Approved | Owner (2026-12-23) |
| DEC-013 | **Local validated product image adapter behind FastAPI UUID endpoint (Phase 4)** | Admin product image uploads (`JPEG`/`PNG`/`WebP` verified by magic bytes, ≤5 MB, generated UUID filenames) store in gitignored `backend/media/products/` and serve via `GET /api/v1/catalog/images/{image_id}` (`nosniff`, UUID lookup only). Keeps DEV working without needing `SUPABASE_SECRET_KEY`; swap adapter to Supabase Storage bucket before production (Phase 10) with zero frontend change. | Local safe default | Engineering |
| DEC-014 | **Built-in Admin-Only Internal Assistant (zero external API)** | Supersedes external LLM/RAG customer chat (DEC-008/§9). Implemented strictly inside FastAPI (`ADMIN` only via `require_admin`) using parameterized PostgreSQL queries and verified operational playbooks (reports, low stock, orders, repairs, CCTV, product/image upload instructions, audit log). Zero external API keys, zero data egress, zero cost, zero hallucinated numbers. | Approved | Owner (2026-12-23) |
| DEC-015 | **PostgreSQL Full-Text Search (GIN `tsvector`) for internal knowledge base (free tier)** | Instead of a paid embedding API or RAM-heavy local ML vector model, admin-editable `knowledge_documents` uses built-in PostgreSQL `to_tsvector('english', ...)` + functional GIN index + `ILIKE` fallback for SKUs/non-English terms. Automatically updates on every INSERT/UPDATE at ₹0 cost. | Approved | Owner (2026-12-23) |
| DEC-016 | **Dynamic `business_settings`, 16-hr default schedule, GPay-only manual payment verification & admin hardening** | Singleton `business_settings` table (`id=1`, RLS enabled) drives dynamic phone, WhatsApp fallback, address, HTTPS map URL, 16-hr working hours default, GPay number fallback / UPI ID, and legal copy across public pages, order confirmation, and `/track`. Every guest order starts `payment_method="GPAY"` / `payment_status="PENDING_VERIFICATION"`; staff/admin manually verifies with optional UTR (audit-logged). Adds `admin_write` 60/min rate limit, Cloudflare Pages `_headers` CSP/HSTS + `_redirects`, and end-to-end `README.md`. | Approved | Owner (2026-12-23) |
| DEC-017 | **Pre-UAT readiness bundle: pluggable Supabase Storage adapter, Admin Users/Audit UI, route code splitting & Render blueprint** | Keeps `STORAGE_BACKEND=local` as zero-config DEV default while adding `STORAGE_BACKEND=supabase` (`supabase://` path prefix, private `product-images` bucket streamed through FastAPI with `nosniff`, zero frontend change). Adds `/admin/users` UI for role grant/revoke + audit trail, lazy-loads secondary routes to trim initial JS bundle, adds `render.yaml` and `docs/PHASE-10-DEPLOYMENT-GUIDE.md`. Owner defers entering real contact/GPay details until UAT/PROD. | Approved | Owner (2026-12-23) |

## Deferred / Require Explicit Future Approval

- **Phone OTP authentication** — deferred; do not configure or expose.
- **Google API scopes beyond `openid`, `email`, `profile`** — not requested; separate review required.
- **Online payments (e.g., Razorpay)** — Phase 8; requires policy and merchant approval.
- **Email/SMS sending to real customers** — requires provider and owner approval.
- **Paid plan upgrades** (Supabase, Cloudflare, Render, LLM, monitoring).
- **Production Google OAuth client, domain/DNS, production deployment, and production migrations.**
- **Public repository visibility** — keep GitHub repo private until owner approves.

## Completed Cleanups

- Removed superseded backend packages (`authlib`, `argon2-cffi`, `argon2-cffi-bindings`, `itsdangerous`) from `backend/pyproject.toml` and `backend/uv.lock`; declared `joserfc>=1.8.0` explicitly; switched to `[tool.uv] package = false` and removed starter `backend/src/`.

## Pending Future Work

- Install `@supabase/supabase-js` in `frontend/` (Phase 2).
