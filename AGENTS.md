# StockPilot repository instructions

Read [PRODUCT](docs/PRODUCT.md), [DESIGN](docs/DESIGN.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [PLAN](PLAN.md) and [README](README.md) before changing code. Inspect [the primary dashboard reference](docs/reference-dashboard.png). Follow the installed Next.js guides specified in frontend/AGENTS.md.

## Boundaries

- Work on the requested phase only. Phase 1 includes account access, themed public pages, the protected dashboard shell and two public system checks. Do not add private business routes, inventory CRUD, analytics, model training, billing, queues or advanced landing animations.
- Use App Router, strict TypeScript, Tailwind v4, Geist, Lucide and next-themes. Keep server validation separate from client interaction. Place reusable controls in components/ui and use shared CSS tokens. Prefer clear names and typed, validated inputs. Do not suppress lint errors or use unchecked TypeScript escape hatches.
- Match the charcoal, orange and warm light palette. Preserve keyboard access, reduced motion, phone layouts, descriptive errors and explicit empty states. Planned modules must remain non-interactive. Do not invent data, predictions, performance scores or connection states.
- Keep FastAPI on Python 3.12 with Pydantic, SQLAlchemy, psycopg and PostgreSQL. Use /api/v1, request-scoped sessions, redacted structured logging and Alembic migrations. Never delete database volumes or run destructive migrations as part of setup.
- Keep data, app logic and the future ML pipeline separate. M5 sales cannot establish stock or supplier history. Use chronological evaluation, leakage-safe features and explicit assumptions for synthetic data.

## Identity and security

- Supabase Auth is the identity provider. Use NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY with @supabase/ssr. Never use secret keys, service-role keys, database credentials or legacy key variables in browser code. Preserve local environment files. Commit only templates.
- Refresh sessions in proxy.ts. Verify authorization at the server operation or page as well. Keep redirects local and email origins trusted. Never log credentials, tokens or callback URLs. Use the local test provider for automated tests.
- Only health and readiness are public API operations. Before introducing any private data, require the verified Supabase JWT subject **and** enforce workspace membership and resource-level authorization. Never accept a browser-provided user ID as proof of identity. Use explicit CORS origins.

## Development workflow

- Inspect changes first. Preserve unrelated files. Use npm ci for a clean install and keep frontend/package-lock.json in sync. Add only dependencies required for this phase. Verify peer ranges and test before major upgrades.
- Run npm run lint, npx tsc --noEmit, npm run build and npm run test:e2e in frontend. Run python -m pytest in backend using the development requirements or the Docker test target. Check Compose, Alembic and live readiness for service changes.
- Report failed and blocked checks, distinguishing local-provider tests from real account verification. Update PLAN.md only for verified work. Do not deploy automatically.
