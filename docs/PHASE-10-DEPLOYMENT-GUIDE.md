# Phase 10 — Production Deployment Guide (Direct DEV → PROD, Free-Tier Ready)

> **Path chosen by owner:** Direct **DEV → PROD** (skipping separate UAT). This fits **Supabase Free's 2 active projects limit** (`hitech-solutions-dev` + `hitech-solutions-prod`) at ₹0/month. Never reuse DEV credentials or database URLs in PROD.

---

## 1. GitHub Repository & CI

1. Push this repository to a **private** GitHub repository (`main` branch protected).
2. Confirm [.github/workflows/ci.yml](../.github/workflows/ci.yml) passes:
   - Backend: `ruff format --check`, `ruff check`, `mypy app`, `pytest`
   - Frontend: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`

---

## 2. Supabase Setup (Repeat Separately for UAT & PROD)

1. Create project **`hitech-solutions-prod`** in Mumbai (`ap-south-1`) or nearest region.
2. **Auth Hardening:**
   - Disable **Allow new users to sign up** (public signups OFF).
   - Enable email/password only (no Google OAuth, no Phone OTP).
   - Set **Site URL** to your Cloudflare Pages URL (e.g., `https://<env>.pages.dev`).
   - Add **Redirect URL** `https://<env>.pages.dev/reset-password`.
   - Create your initial admin account in **Authentication → Users**.
3. **Database Migrations (Alembic only):**
   ```powershell
   cd backend
   $env:DATABASE_URL = "<UAT_OR_PROD_POOLER_DSN_WITH_sslmode=require>"
   .venv\Scripts\alembic.exe upgrade head
   .venv\Scripts\alembic.exe check
   ```
   Verify all **15 tables** show `RLS enabled` in Supabase Table Editor.
4. **Bootstrap Initial Admin Role:**
   ```powershell
   cd backend
   .venv\Scripts\python.exe -m app.scripts.grant_admin --user-id <SUPABASE_USER_UUID> --email <ADMIN_EMAIL> --role ADMIN
   ```
5. **Product Image Storage Bucket (Required for Cloud Persistence):**
   - Go to **Storage → New bucket**.
   - Name: **`product-images`**
   - **Public bucket: OFF** (keep it **private** — FastAPI serves validated bytes with `nosniff` and UUID lookup via `GET /api/v1/catalog/images/{id}`).
   - Copy the project's server-side **`sb_secret_...`** key into Render's `SUPABASE_SECRET_KEY` (never put it in Cloudflare/frontend).

---

## 3. Backend Deployment on Render (Docker)

1. Connect your private GitHub repo to Render and select **[render.yaml](../render.yaml)** (or create a Web Service with Root Directory `backend`, Runtime `Docker`).
2. Fill every `sync: false` environment variable in Render's dashboard:
   - `APP_ENV`: `production`
   - `APP_URL`: `https://<your-pages-domain>`
   - `API_URL`: `https://<your-render-service>.onrender.com`
   - `ALLOWED_ORIGINS`: `https://<your-pages-domain>` (comma-separated, **HTTPS only**, never `*`)
   - `DATABASE_URL`: `postgresql+psycopg://...pooler...?sslmode=require` (URL-encode special password characters)
   - `SUPABASE_URL`: `https://<PROJECT_REF>.supabase.co`
   - `STORAGE_BACKEND`: `supabase`
   - `STORAGE_BUCKET_PRODUCTS`: `product-images`
   - `SUPABASE_SECRET_KEY`: server-only key (used exclusively for private `product-images` Storage bucket)
   - `AI_ENABLED`: `false`
3. Deploy and verify:
   - `GET https://<your-render-service>.onrender.com/api/v1/health` → `{"status":"ok"}`
   - `GET https://<your-render-service>.onrender.com/api/v1/ready` → `{"status":"ready","checks":{"database":"ok"}}`

> **Free-tier note:** Render free web services sleep after ~15 min of inactivity; first request after sleep takes ~30–50 seconds. Single-instance in-memory rate limiting works cleanly for free-tier traffic.

---

## 4. Frontend Deployment on Cloudflare Pages

1. Connect your private GitHub repo to **Cloudflare Pages**.
2. Build settings:
   - **Root directory:** `frontend`
   - **Build command:** `npm ci && npm run build`
   - **Build output directory:** `dist`
3. Environment variables (**public values only — never `SUPABASE_SECRET_KEY` or `DATABASE_URL`**):
   - `VITE_APP_ENV`: `production`
   - `VITE_API_BASE_URL`: `https://<your-render-service>.onrender.com/api/v1`
   - `VITE_SUPABASE_URL`: `https://<PROJECT_REF>.supabase.co`
   - `VITE_SUPABASE_PUBLISHABLE_KEY`: `sb_publishable_...`
4. Before go-live, update the CSP `connect-src` header in [frontend/public/_headers](../frontend/public/_headers) to allow your live Render API URL and Supabase project URL.
5. `frontend/public/_redirects` automatically handles SPA deep links (`/shop`, `/track`, `/admin/*`).

---

## 5. Post-Deploy Owner Checklist (When Moving to UAT / PROD)

- [ ] Sign in at `https://<your-domain>/admin/login`.
- [ ] Open **`/admin/settings`** and enter real **phone number**, **address**, exact **16-hour opening–closing window**, **GPay number / UPI ID**, **GSTIN**, **Warranty**, **Privacy Notice**, and **Terms**; tick **Approved for public**.
- [ ] Open **`/admin/products`** and upload 1–2 real products + photos; confirm image loads after a Render restart (verifies Supabase Storage persistence).
- [ ] Run end-to-end smoke test: browse `/shop` → submit confirmed guest order → verify GPay number & ref on confirmation + `/track` → verify GPay UTR in `/admin/operations` → inspect `/admin/users` **Audit Logs**.
- [ ] Test password reset flow (`/admin/forgot-password` → email → `/reset-password`).
- [ ] Run `pip-audit` and `npm audit` with zero critical/high findings.
- [ ] Verify automated Supabase backups / export schedule before launching PROD.
