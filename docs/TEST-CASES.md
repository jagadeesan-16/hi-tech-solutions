# HI-Tech Solutions — Master Test Cases & Verification Matrix

Last updated: **2026-12-23**  
All automated tests run offline with zero paid APIs or external dependencies. Manual smoke cases (`TC-MAN-*`) are executed once on Production right after deployment.

---

## Automated Test Suites Summary

| Layer | Suite File | Focus |
|---|---|---|
| Backend Unit | `backend/tests/unit/test_config.py` | Env validation, HTTPS CORS, no wildcards, DB driver prefix |
| Backend Unit | `backend/tests/unit/test_health.py` | `/health`, `/ready`, headers, CORS allowlist |
| Backend Unit | `backend/tests/unit/test_errors_and_logging.py` | Error envelope `{code, message, requestId}`, secret redaction |
| Backend Unit | `backend/tests/unit/test_security_jwt.py` | ES256 JWKS verification, `iss`/`aud`/`exp`/`sub`, fail-closed |
| Backend Unit | `backend/tests/unit/test_check_db.py` | Read-only DB probe redaction & normalization |
| Backend Unit | `backend/tests/unit/test_catalog.py` | Slugify, stock availability, magic-byte upload, traversal block, Supabase Storage (`respx`) |
| Backend Unit | `backend/tests/unit/test_services.py` | State machines, `confirmed: true`, phone matching, quotation totals |
| Backend Unit | `backend/tests/unit/test_assistant.py` | Assistant RBAC, ref/phone/FTS lookup, zero external API |
| Backend Security | `backend/tests/security/test_rbac.py` | Deny-by-default roles, anti-lockout, audit redaction |
| Backend Security | `backend/tests/security/test_rate_limit.py` | Sliding-window `429`, `Retry-After`, ignores spoofed `X-Forwarded-For` |
| Backend Security | `backend/tests/security/test_settings_and_gpay.py` | Dynamic phone/UPI/HTTPS map validation, GPAY-only default, manual verification RBAC |
| **Backend E2E** | `backend/tests/e2e/test_full_lifecycle.py` | **22-route unauth 401 matrix, 10-route STAFF 403 matrix, PROD hardening (`docs=404`, HSTS), guest tampering (`422`), body limit (`413`)** |
| Frontend Unit | `frontend/src/lib/api-client.test.ts` | Envelope parsing, Bearer token injection, error kinds |
| Frontend Unit | `frontend/src/features/auth/auth-validation.test.ts` | Zod schemas, open-redirect guard, safe error messages |
| Frontend Unit | `frontend/src/features/auth/AdminLoginPage.test.tsx` | Email/password only (no Google/signup/OTP), session expired alert |
| Frontend Unit | `frontend/src/features/catalog/catalog-api.test.ts` | INR paise formatting, rupee parsing, availability badges |
| Frontend Unit | `frontend/src/features/settings/settings-api.test.ts` | `tel:`, WhatsApp `+91`, and `upi://pay` link builders |
| **Frontend E2E** | `frontend/src/features/services/guest-flows.test.tsx` | **2-step Repair Review & Confirm checkbox, `/track` order + dynamic GPay box** |
| **Frontend E2E** | `frontend/src/features/settings/DynamicPublicPages.test.tsx` | **Dynamic Contact/About/Privacy/Terms + honest unset placeholders** |
| Frontend Smoke | `frontend/src/App.test.tsx` | Brand hero, CTAs, logo, honest API offline status |

---

## Detailed Test Cases

### A. Public Storefront & Dynamic Business Settings

| ID | Scenario | Steps | Expected Result | Type |
|---|---|---|---|---|
| TC-001 | Home page renders brand & CTAs | Load `/` | Logo, hero, Shop/Book Repair CTAs, and live/honest API badge render | Auto (`App.test.tsx`) |
| TC-002 | Unset settings stay honest | Call `GET /api/v1/public/settings` with no row | Returns `payment_method_only: "GPAY"`, 16-hr default `working_hours`, `phone: null`, `effective_gpay_number: null` | Auto (`test_full_lifecycle.py`) |
| TC-003 | Dynamic `/contact` renders live phone, 16-hr hours & GPay | Mock/save settings and visit `/contact` | Displays phone, `GPay Only` badge, 16-hr hours, UPI ID, address | Auto (`DynamicPublicPages.test.tsx`) |
| TC-004 | Unapproved policies show draft badge | Load `/privacy` & `/terms` with `is_approved_for_public=false` | Both display `Draft Pending Owner Review` badge | Auto (`DynamicPublicPages.test.tsx`) |
| TC-005 | Safe URL builders reject malformed data | Call `buildTelUrl`, `buildWhatsAppUrl`, `buildGpayUpiUrl` | Normalizes 10-digit Indian numbers; rejects invalid UPI/short phone | Auto (`settings-api.test.ts`) |
| TC-006 | Settings reject insecure map URL & unknown fields | `PATCH /api/v1/admin/settings` with `http://` map URL or extra key | Rejected with `422` | Auto (`test_settings_and_gpay.py`) |

### B. Guest Workflows (No Login Required)

| ID | Scenario | Steps | Expected Result | Type |
|---|---|---|---|---|
| TC-010 | Repair booking enforces 2-step Review & Confirm | Fill `/book-service` → click *Review & Confirm* | Submit button stays **disabled** until checkbox ticked; sends `confirmed: true` | Auto (`guest-flows.test.tsx`) |
| TC-011 | Server rejects unconfirmed repair/CCTV | `POST /api/v1/repairs` or `/cctv-requests` with `confirmed: false` | Returns `422` | Auto (`test_full_lifecycle.py`) |
| TC-012 | Server blocks guest price/payment tampering | `POST /api/v1/orders/guest` with extra `total_paise: 1`, `payment_status: "VERIFIED"` | Rejected with `422` (`extra="forbid"`) | Auto (`test_full_lifecycle.py`) |
| TC-013 | Order tracking shows dynamic GPay box | Search `HT-ORD-...` + phone on `/track` | Shows `GPAY`, `PENDING VERIFICATION`, dynamic GPay number, UPI ID & `upi://pay` link | Auto (`guest-flows.test.tsx`) |
| TC-014 | Wrong phone cannot track another customer's order | `POST /api/v1/track` with valid ref + mismatched phone | Denied safely via constant-time check | Auto (`test_services.py`) |

### C. Admin Auth, RBAC & Session Security

| ID | Scenario | Steps | Expected Result | Type |
|---|---|---|---|---|
| TC-020 | Admin login has no Google/signup/OTP | Render `/admin/login` | Email/password form + Forgot Password only (idle timeout stays enforced silently) | Auto (`AdminLoginPage.test.tsx`) |
| TC-021 | Expired session shows clear alert | Visit `/admin/login?reason=session_expired` | Renders session expiry banner | Auto (`AdminLoginPage.test.tsx`) |
| TC-022 | Unauthenticated access fails closed | Call all 22 `/admin/*` & `/staff/*` routes without JWT | All 22 return `401` with standard `{error: {code, message, requestId}}` | Auto (`test_full_lifecycle.py`) |
| TC-023 | `STAFF` denied on all `ADMIN`-only routes | Call 10 `/admin/*` routes with `STAFF` role | All 10 return `403`; `/staff/*` reads return `200` | Auto (`test_full_lifecycle.py`) |
| TC-024 | Last active `ADMIN` cannot be locked out | Attempt to revoke sole active `ADMIN` role | Blocked cleanly (`409`) | Auto (`test_rbac.py`) |
| TC-025 | Open redirect blocked on login `next` param | Pass `https://evil.com` or `//evil.com` | Sanitized to `/admin` | Auto (`auth-validation.test.ts`) |
| TC-026 | Forged/expired/wrong-aud JWT rejected | Pass tampered or HS256 JWT | Rejected (`401`) | Auto (`test_security_jwt.py`) |

### D. Catalog, Inventory & Image Upload Security

| ID | Scenario | Steps | Expected Result | Type |
|---|---|---|---|---|
| TC-030 | Availability state logic | Test `in_stock`, `low_stock`, `out_of_stock`, `check_availability` | Exact threshold mapping including reserved qty | Auto (`test_catalog.py`) |
| TC-031 | Magic-byte image validation | Upload valid JPEG/PNG/WebP vs SVG/HTML/EXE/>5 MB | Valid accepted; dangerous/oversized rejected (`422`/`413`) | Auto (`test_catalog.py`) |
| TC-032 | Path traversal blocked | Resolve `../../.env` and `supabase://../secret` | Returns `None` / raises `422` | Auto (`test_catalog.py`) |
| TC-033 | Supabase Storage adapter (private bucket) | Upload → fetch → delete with `STORAGE_BACKEND=supabase` | Uses `supabase://` prefix, `x-upsert: false`, server key only | Auto (`test_catalog.py`) |

### E. Internal Assistant, Rate Limiting & Production Hardening

| ID | Scenario | Steps | Expected Result | Type |
|---|---|---|---|---|
| TC-040 | Assistant denies `STAFF` & unauth | Call `/api/v1/admin/assistant/*` | `401` unauth, `403` `STAFF` | Auto (`test_assistant.py`, `test_full_lifecycle.py`) |
| TC-041 | Sliding-window rate limit enforced | Exceed per-IP limit | Returns `429 RATE_LIMITED` + `Retry-After`; ignores spoofed `X-Forwarded-For` | Auto (`test_rate_limit.py`) |
| TC-042 | Production mode disables docs & sets HSTS | Boot with `APP_ENV=production` | `/docs`, `/redoc`, `/openapi.json` → `404`; HSTS, CSP/headers, `no-store`, `nosniff`, `DENY` set | Auto (`test_full_lifecycle.py`) |
| TC-043 | Oversized JSON request rejected | Send `content-length: 2000000` to `/api/v1/track` | Returns `413 PAYLOAD_TOO_LARGE` | Auto (`test_full_lifecycle.py`) |
| TC-044 | RLS enabled on all 15 DB tables | Inspect `backend/alembic/versions/*.py` | All 15 `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` statements present | Verified |
| TC-045 | Zero known dependency vulnerabilities | Run `pip-audit` & `npm audit --omit=dev` | 0 backend vulns, 0 frontend prod vulns | Verified |

### F. Post-Deploy Production Manual Smoke Checklist

| ID | Check | Expected Result |
|---|---|---|
| TC-MAN-01 | `GET https://<api>.onrender.com/api/v1/health` & `/ready` | `{"status":"ok"}` and `{"status":"ready","checks":{"database":"ok"}}` |
| TC-MAN-02 | `GET https://<api>.onrender.com/docs` | `404` (hidden in PROD) |
| TC-MAN-03 | Admin login at `https://<site>/admin/login` | Signs in, verifies `/api/v1/auth/me`, shows `ADMIN` badge |
| TC-MAN-04 | Save real phone, address, 16-hr window & GPay UPI in `/admin/settings` | `/contact` & footer immediately show saved values |
| TC-MAN-05 | Upload product + photo in `/admin/products` → restart Render → reload `/shop` | Image still loads (proves Supabase Storage persistence) |
| TC-MAN-06 | Place guest order → note `HT-ORD-...` → check `/track` → Verify GPay UTR in `/admin/operations` | Status flips to `VERIFIED` and appears in `/admin/users` **Audit Logs** |
| TC-MAN-07 | Test `/admin/forgot-password` → email → `/reset-password` | Password reset completes cleanly |
| TC-MAN-08 | Query `/admin/assistant` for `"summary"`, `"low stock"`, and new `HT-ORD-...` | Returns live DB numbers with zero external API call |
| TC-MAN-09 | Confirm Supabase Table Editor shows **RLS enabled** on all 15 tables | 15/15 green; anon key cannot read any table |
