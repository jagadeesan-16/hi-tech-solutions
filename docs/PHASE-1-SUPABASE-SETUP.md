# Phase 1 — Supabase DEV Setup Checklist

Follow these steps directly in your Supabase dashboard and local terminal.
**Security rule:** never paste database passwords, connection strings, or API keys into chat, Git, or screenshots.

## 1. Create the Dedicated DEV Project

1. Sign in to https://supabase.com/dashboard and create a **new project** named `hitech-solutions-dev` (keep DEV separate from future UAT and PROD projects).
2. Choose an India/nearby region (check current plan limits, pause/sleep rules, and quotas first).
3. Generate and store a strong database password in your password manager.
4. *(Optional now; required before Phase 6)* Under **Database → Extensions**, enable **`vector`** (`pgvector`).

## 2. Create Ignored Local `.env` Files

From `d:\hi-tech-solutions`:

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

Both `.env` files are ignored by `.gitignore`. Verify with `git status` after editing.

## 3. Fill Credentials Locally

### `backend/.env`
- `APP_ENV=development`
- `DATABASE_URL`: Open Supabase **Connect** → select the appropriate pooler connection string → change the scheme prefix from `postgresql://` to **`postgresql+psycopg://`**, **URL-encode** special characters in the password (`@`, `#`, `:`, `/`, `?`, `%`), and ensure **`?sslmode=require`** is present.
- `SUPABASE_URL`: `https://<PROJECT_REF>.supabase.co` *(issuer and JWKS URLs derive automatically, or set them explicitly).*
- Leave `SUPABASE_SECRET_KEY` blank, `AI_ENABLED=false`, email keys blank, and payment keys blank.

### `frontend/.env` (browser-safe values ONLY)
- `VITE_APP_ENV=development`
- `VITE_API_BASE_URL=http://localhost:8000/api/v1`
- `VITE_SUPABASE_URL=https://<PROJECT_REF>.supabase.co`
- `VITE_SUPABASE_PUBLISHABLE_KEY`: `sb_publishable_...` from **Project Settings → API Keys** *(never use a `secret` / `service_role` key here).*

## 4. Verify Read-Only Connection (No Schema Changes)

```powershell
cd d:\hi-tech-solutions\backend
.venv\Scripts\python.exe -m app.scripts.check_db
```

Expected output: `Environment: development`, `Database: connected`, PostgreSQL version, and `pgvector` status. `GET http://localhost:8000/api/v1/ready` will also switch from `503` to `200 {"status":"ready","checks":{"database":"ok"}}`.

## 5. Next (Phase 2 Prep — Do Not Share Secrets)

Once Phase 1 verifies cleanly, record only **non-secret metadata** (project ref name, region, date verified) in `docs/PROJECT-PROGRESS.md` and proceed to **Phase 2** (`@supabase/supabase-js` + Google OAuth web client configured directly in Google Cloud Console & Supabase Auth with `openid`, `email`, `profile` only).
