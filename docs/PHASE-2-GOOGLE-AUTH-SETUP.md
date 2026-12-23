# Phase 2 — Supabase Auth & Google OAuth Setup Checklist

Configure these directly in **Supabase Dashboard** and **Google Cloud Console**.
**Never paste Google Client Secret or API keys into chat, Git, or `frontend/.env`.**

## 1. Supabase Auth → URL Configuration (DEV)

1. Open your **`hitech-solutions-dev`** project → **Authentication → URL Configuration**.
2. Set **Site URL** to:
   ```text
   http://localhost:5173
   ```
3. Under **Redirect URLs**, add these **exact** URLs (no wildcards):
   ```text
   http://localhost:5173/auth/callback
   http://localhost:5173/reset-password
   ```
4. Under **Authentication → Sign In / Providers → Email**:
   - Ensure **Email** provider is enabled.
   - Ensure **Confirm email** is **ON** (email verification required).
   - Keep **Phone** provider **OFF** (deferred).

## 2. Google OAuth Web Client (DEV)

1. Open **Google Cloud Console** → create/select a project for DEV.
2. Configure **OAuth consent screen**:
   - App name: `HI-Tech Solutions (DEV)`
   - Request **only** basic sign-in scopes: `openid`, `email`, `profile` (no Drive, Gmail, Calendar, or extra APIs).
   - Add your test email(s) as **Test users** while in Testing mode.
3. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID** → **Web application**.
4. Under **Authorized JavaScript origins**, add:
   ```text
   http://localhost:5173
   ```
5. Under **Authorized redirect URIs**, copy the **exact Callback URL** shown in **Supabase Dashboard → Authentication → Sign In / Providers → Google** (format: `https://<PROJECT_REF>.supabase.co/auth/v1/callback`).
6. In **Supabase Dashboard → Authentication → Sign In / Providers → Google**:
   - Toggle **Enable Sign in with Google** ON.
   - Paste the **Client ID** and **Client Secret** directly there (never in `frontend/.env`, `backend/.env`, or Git).
   - Save.

## 3. Manual DEV Verification Checklist

- [ ] Email/password sign-up sends verification email; unverified login is blocked.
- [ ] Clicking verification link activates account and redirects to `/auth/callback` → `/account`.
- [ ] Password reset sends recovery link → `/reset-password` updates password cleanly.
- [ ] Google Sign-In works end to end and redirects cleanly to `/account`.
- [ ] Sign-out clears session and protected `/account` redirects back to `/login`.
- [ ] Cancelling Google Sign-In shows a clean error message on `/auth/callback`.
- [ ] Open-redirect query (`?next=https://evil.example`) falls back safely to `/account`.
