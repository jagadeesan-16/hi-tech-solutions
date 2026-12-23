# Architecture Overview

Modular monolith aligned with [HI-Tech-Solutions-Project-Instructions-UPDATED.md](../HI-Tech-Solutions-Project-Instructions-UPDATED.md) §4 & §21.

```text
Browser (React + TypeScript + Vite on Cloudflare Pages)
  ├── Supabase Auth JS SDK ──→ Supabase Auth ──→ Google OAuth / Email+Password
  │                              └── returns Supabase session/access JWT
  │
  └── HTTPS Authorization: Bearer <access_token> ──→ FastAPI API (Render)
                                                       ├── verifies JWT/JWKS + claims
                                                       ├── resolves profile & role (DB)
                                                       ├── enforces RBAC + ownership
                                                       ├── SQLAlchemy 2.x async ──→ Supabase PostgreSQL + pgvector
                                                       ├── LangChain/LangGraph (Phase 6+, AI_ENABLED flag)
                                                       └── outbox_events ──→ Python worker (Render)
```

## Boundaries

- **Identity & Auth:** Supabase Auth (`auth` schema managed by Supabase; never modified directly).
- **Business Logic & Authorization:** FastAPI only. All business mutations go through `/api/v1/*`.
- **Database Migrations:** Alembic solely owns application tables.
- **Storage:** Supabase Storage with private buckets by default and signed access where needed.
- **Environments:** Separate DEV, UAT, and PROD Supabase projects, OAuth clients, API/worker services, and frontend deployments.
