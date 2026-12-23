# Phase 2 — Admin-Only Supabase Auth Setup Checklist

No Google Cloud Console setup, no billing card, and no customer signup are required.
**Never paste passwords or keys into chat, Git, or `frontend/.env`.**

## 1. Disable Public Signups in Supabase Auth

1. Open your **`hitech-solutions-dev`** project in https://supabase.com/dashboard.
2. Go to **Authentication → Sign In / Providers**:
   - **Email:** keep **Enabled**.
   - **Phone:** keep **OFF**.
   - **Google:** keep **OFF** *(not used)*.
3. Go to **Authentication → Sign In / Providers** (or **User Signups / Settings** depending on dashboard version):
   - Turn **OFF** **"Allow new users to sign up"** so nobody on the internet can create an account.
4. Go to **Authentication → URL Configuration**:
   - **Site URL:** `http://localhost:5173`
   - **Redirect URLs:** add `http://localhost:5173/reset-password`
5. *(Recommended for session expiry)* Go to **Authentication → Settings / Sessions**:
   - Set **JWT expiry** to a short duration (e.g. `1800` seconds = 30 minutes) and configure inactivity timeout as supported by your plan.

## 2. Pre-Create Your Admin Account

1. Go to **Authentication → Users → Add user → Create new user**.
2. Enter your admin email and a strong password (save in your password manager).
3. Check **Auto Confirm User** so you can sign in immediately in DEV.
4. Click **Create user**. *(In Phase 3, this user's UUID will be assigned `ADMIN` in PostgreSQL `user_roles` — FastAPI denies admin access by default until mapped in DB.)*

## 3. Verify Locally

1. Open **http://localhost:5173/admin/login** (or click the subtle **Admin** link in the footer).
2. Confirm there is **no Google button**, **no Signup link**, and **no Phone OTP**.
3. Sign in with your pre-created admin account → lands on **`/admin`** showing your session expiry timer and **Sign out** button.
4. Confirm public customers can browse `/`, `/shop`, `/services`, `/book-service`, `/request-quotation`, and `/contact` without signing in.
