# HI-Tech Solutions — Production Runbook (₹0 Free Tier)

Last updated: **2026-12-23**  
Path: **Direct DEV → PROD** (DEV + PROD fit inside **Supabase Free's 2 active projects limit**).

> **Ownership & Privacy:** All 4 accounts (**GitHub**, **Supabase**, **Render**, **Cloudflare**) belong 100% to the owner. Never paste database passwords, `sb_secret_...` keys, or admin passwords in chat or Git.

---

## 1. Live Architecture After Deploy

| Component | Platform (Free Tier) | Example Public URL | Cost |
|---|---|---|---|
| **Frontend (SPA)** | Cloudflare Pages | `https://hi-tech-solutions.pages.dev` | ₹0/mo |
| **Backend API** | Render (Docker Web Service) | `https://hitech-solutions-api.onrender.com` | ₹0/mo |
| **Database, Auth & Storage** | Supabase PROD (`hitech-solutions-prod`) | `https://<PROD_REF>.supabase.co` | ₹0/mo |
| **CI Testing** | GitHub Actions (`jagadeesan-16/hi-tech-solutions`) | Private repo Actions tab | ₹0/mo |

> **Free-tier behavior note:** Cloudflare Pages never sleeps. Render's free web service sleeps after ~15 min of inactivity; the first API call after sleeping takes ~30–50 seconds. Optional free fix: add **UptimeRobot** pinging `GET https://<RENDER_URL>/api/v1/health` every 5 minutes.

---

## 2. Step-by-Step Deployment Checklist

### Step A — Create Supabase PROD Project (~5 min)
1. Open https://supabase.com/dashboard → **New project**.
2. Name: **`hitech-solutions-prod`**, Region: **Mumbai (`ap-south-1`)** (or nearest), save strong DB password offline.
3. **Authentication → Sign In / Providers → Email:**
   - Turn **OFF** *Allow new users to sign up*.
   - Keep **Email** only (no Google OAuth, no Phone OTP).
4. **Authentication → Users → Add user → Create new user:**
   - Create your PROD admin email + strong password.
   - Copy its **User UID** (`<PROD_ADMIN_UUID>`).
5. **Storage → New bucket:**
   - Name: **`product-images`**
   - **Public bucket: OFF** (keep **private** — FastAPI streams validated images with `nosniff`).
6. **Connect → Session pooler:** copy the Postgres connection string (URL-encode special password characters if any).
7. **Project Settings → API Keys:** note:
   - `SUPABASE_URL`: `https://<PROD_REF>.supabase.co`
   - `sb_publishable_...` → for **Cloudflare Pages** ONLY (`VITE_SUPABASE_PUBLISHABLE_KEY`)
   - `sb_secret_...` → for **Render** ONLY (`SUPABASE_SECRET_KEY`, used strictly for private `product-images` bucket)

### Step B — Run Database Migrations & Grant Admin (Run Locally, Never Paste DSN)
```powershell
cd d:\hi-tech-solutions\backend

# Set ONLY in this PowerShell session (never saved to repo)
$env:DATABASE_URL = "postgresql+psycopg://USER:URL_ENCODED_PASSWORD@PROD_POOLER_HOST:PORT/postgres?sslmode=require"

.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\alembic.exe check
.venv\Scripts\python.exe -m app.scripts.grant_admin --user-id <PROD_ADMIN_UUID> --email <PROD_ADMIN_EMAIL> --role ADMIN

# Clear DSN from session when finished
Remove-Item Env:DATABASE_URL
```
Verify in **Supabase → Table Editor** that all **15 tables** show **RLS enabled**.

---

### Step C — Deploy Backend on Render (~5 min)
1. Open https://dashboard.render.com → **Continue with GitHub** (`jagadeesan-16`).
2. **New + → Blueprint** (or **Web Service** → select `jagadeesan-16/hi-tech-solutions`, root dir `backend`, runtime `Docker`).
3. Render loads [render.yaml](../render.yaml). Fill these **Environment Variables**:

| Key | Value |
|---|---|
| `APP_ENV` | `production` |
| `APP_URL` | `https://<your-pages-domain>.pages.dev` |
| `API_URL` | `https://<your-render-service>.onrender.com` |
| `ALLOWED_ORIGINS` | `https://<your-pages-domain>.pages.dev` *(HTTPS only, no trailing slash, no `*`)* |
| `DATABASE_URL` | PROD Session pooler DSN (`postgresql+psycopg://...?sslmode=require`) |
| `SUPABASE_URL` | `https://<PROD_REF>.supabase.co` |
| `SUPABASE_JWT_AUDIENCE` | `authenticated` |
| `STORAGE_BACKEND` | `supabase` |
| `STORAGE_BUCKET_PRODUCTS` | `product-images` |
| `SUPABASE_SECRET_KEY` | PROD `sb_secret_...` key *(server-only)* |
| `AI_ENABLED` | `false` |
| `LOG_LEVEL` | `INFO` |

4. Deploy and check:
   - `https://<RENDER_URL>/api/v1/health` → `{"status":"ok"}`
   - `https://<RENDER_URL>/api/v1/ready` → `{"status":"ready","checks":{"database":"ok"}}`
   - `https://<RENDER_URL>/docs` → **`404`** (hidden in PROD)

---

### Step D — Deploy Frontend on Cloudflare Pages (~3 min)
1. Open https://dash.cloudflare.com → **Workers & Pages → Create → Pages → Connect to Git**.
2. Select **`jagadeesan-16/hi-tech-solutions`**.
3. Build settings:
   - **Production branch:** `main`
   - **Root directory:** `frontend`
   - **Build command:** `npm ci && npm run build`
   - **Build output directory:** `dist`
4. Add **Environment Variables (public values only — NEVER `SUPABASE_SECRET_KEY` or `DATABASE_URL`)**:

| Key | Value |
|---|---|
| `VITE_APP_ENV` | `production` |
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com/api/v1` |
| `VITE_SUPABASE_URL` | `https://<PROD_REF>.supabase.co` |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | PROD `sb_publishable_...` key |

5. Click **Save and Deploy**. Copy your live `https://<your-pages-domain>.pages.dev` URL.
6. Back in **Render**, verify `APP_URL` and `ALLOWED_ORIGINS` match that exact HTTPS URL (no trailing slash).
7. Back in **Supabase PROD → Authentication → URL Configuration:**
   - **Site URL:** `https://<your-pages-domain>.pages.dev`
   - **Redirect URLs:** add `https://<your-pages-domain>.pages.dev/reset-password`

---

### Step E — Optional Tightening of CSP Header (Recommended After URLs Are Known)
Update `connect-src` in [frontend/public/_headers](../frontend/public/_headers) to replace wildcards with your exact Render API origin and Supabase project origin, then push to `main`.

---

## 3. Go-Live Owner Checklist (Execute After Deploy)

Run `TC-MAN-01` through `TC-MAN-09` from [TEST-CASES.md](./TEST-CASES.md):
- [ ] Sign in at `https://<your-pages-domain>/admin/login`.
- [ ] Enter real **phone number**, **address**, exact **16-hr schedule**, **GPay UPI ID**, **GSTIN**, **Warranty**, **Privacy Notice**, and **Terms** in **`/admin/settings`** (tick *Approved for public*).
- [ ] Upload a real product + photo in **`/admin/products`**, restart Render service, and confirm the image still renders on `/shop`.
- [ ] Submit one real guest order → verify `HT-ORD-...` + dynamic GPay box on confirmation and `/track` → verify GPay UTR in `/admin/operations` → confirm entry appears in **`/admin/users` → Audit Logs**.
- [ ] Test password reset (`/admin/forgot-password` → `/reset-password`).
- [ ] Query **`/admin/assistant`** (`summary`, `low stock`, and the new `HT-ORD-...` ref).

---

## 4. Where to Check Logs & Errors

| Layer | Location | Key Field |
|---|---|---|
| **API requests / 4xx / 5xx / tracebacks** | Render → `hitech-solutions-api` → **Logs** | Search by `requestId` (secrets auto-redacted) |
| **Auth, Postgres & Storage errors** | Supabase PROD → **Logs** | Filter by Auth / Postgres / Storage |
| **Frontend build / deploy** | Cloudflare Pages → **Deployments → Build log** | Exact build error |
| **CI pipeline** | GitHub → **Actions** tab | `ruff`, `mypy`, `pytest`, `eslint`, `tsc`, `vitest`, `build` |
| **Admin/staff actions** | App → **`/admin/users` → Audit Logs** | Immutable DB trail with `request_id` |
| **Browser error** | DevTools (`F12`) → **Network** | Response body `{error: {code, message, requestId}}` |

---

## 5. Future Updates & Rollback

- **Updating the app:** Make changes → pass local tests → `git push origin main` → GitHub Actions checks → Cloudflare Pages auto-deploys; trigger **Manual Deploy → Deploy latest commit** on Render (`autoDeploy: false` in `render.yaml` gives you explicit control over PROD API releases).
- **Rolling back:** On **Cloudflare Pages**, click **Rollback** on the previous deployment. On **Render**, click **Rollback** to the prior deploy image. Keep Alembic migrations backward-compatible where possible.
- **Database backups:** Periodically export schema/data from Supabase PROD (or upgrade Supabase when revenue justifies automated daily PITR backups).
