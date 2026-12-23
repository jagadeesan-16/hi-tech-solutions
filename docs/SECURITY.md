# Security Baseline

Summary of enforced practices from [HI-Tech-Solutions-Project-Instructions-UPDATED.md](../HI-Tech-Solutions-Project-Instructions-UPDATED.md) §6, §10, §13.2 & §21.5.

## Credential Classification

- **Public configuration (safe in `VITE_*`):** `VITE_APP_ENV`, `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`.
- **Server-only secrets (ignored local `.env` / host encrypted env store):** `DATABASE_URL`, `SUPABASE_SECRET_KEY`, `EMAIL_PROVIDER_API_KEY`, `LLM_API_KEY`, `LANGSMITH_API_KEY`, `PAYMENT_KEY_SECRET`, `PAYMENT_WEBHOOK_SECRET`, deploy tokens.
- **Dashboard-only secrets (Google Cloud Console + Supabase Auth):** Google OAuth Client Secret (never in frontend or Git).
- **Personal data:** customer identity, addresses, phone numbers, repair/CCTV site details, messages, uploaded documents.

## Core Controls

- Cryptographic JWT/JWKS verification (`iss`, `aud`, `exp`, `alg`, unknown `kid` refresh, fail closed).
- Never accept `user_id`, `role`, `is_admin`, price, stock, or payment state from client payloads.
- Default new users to `CUSTOMER`; roles stored in application DB tables, never user-editable `user_metadata`.
- Admin MFA / step-up verification required before privileged actions and role changes; all audited.
- Strict CORS allowlist, HTTPS in UAT/PROD, CSP, secure headers, rate limits, request size limits, timeouts.
- Never log bearer tokens, refresh tokens, OAuth codes, cookies, authorization headers, or raw PII.
- Privacy: align notice, consent, access/correction/erasure, retention, and processor contracts with India's DPDP Rules 2025 (verify legal requirements before claiming compliance).
