# HI-Tech-IT-Solutions — Project & Security Summary

Generated PDFs (ready to share or print):
- **[HI-Tech-IT-Solutions-Project-Overview.pdf](./HI-Tech-IT-Solutions-Project-Overview.pdf)** — Business overview, live URLs, features, tech stack, architecture, 15-table DB schema, cost/capacity/scaling roadmap, and testing summary.
- **[HI-Tech-IT-Solutions-Security-Report.pdf](./HI-Tech-IT-Solutions-Security-Report.pdf)** — Defense-in-depth security controls, auth/JWT/RBAC, CSP/CORS/HSTS, rate limiting, upload/CSV/SQL protections, live production audit results (`0 Critical / 0 High`), and ongoing owner checklist.

## Key Live URLs
- **Website:** https://hi-tech-it-solutions.hitech-tvm.workers.dev
- **Admin Login:** https://hi-tech-it-solutions.hitech-tvm.workers.dev/admin/login
- **Backend API:** https://hitech-solutions-api.onrender.com/api/v1

## Audit Snapshot (2026-12-24)
- **Vulnerabilities:** `pip-audit` `0` · `npm audit --omit=dev` `0`
- **Database RLS:** `15 / 15` tables enabled
- **Tests:** Backend `62/62` (`ruff` & `mypy --strict` clean) · Frontend `21/21` (`eslint`, `tsc -b`, `vite build` clean)
- **Live Probes:** `/docs`, `/redoc`, `/openapi.json` → `404` · Unauth admin/staff/export routes → `401` · Forged `alg: none` JWT → `401` · Unknown/old CORS → `400` · Path traversal → `404` · XSS/exec sinks → `0`
