# StockPilot architecture

## Service boundaries

The host runs Next.js App Router. The browser uses the Next application for account operations and calls the versioned FastAPI system routes directly. Compose runs the API and PostgreSQL 17 on its project network with loopback-only host ports. Supabase manages identity. PostgreSQL will hold business data. There is no second password store.

## Web application

- Server Components in `frontend/app` render the public pages and the authenticated overview. Client components handle form state, appearance, account disclosure, mobile navigation and connection checks.
- `app/layout.tsx` loads Geist and Geist Mono locally and installs next-themes. `app/globals.css` owns shared tokens. Page styles cover each layout. The customized shadcn/ui controls use a Radix Dialog sheet for focus management and dismissal.
- `lib/api.ts` accepts only versioned paths, a response type guard, optional cancellation, an eight-second default timeout and an optional bearer token. It checks HTTP status and JSON shape and rejects redirects. Neither public status request sends a token. Each status is independent and refreshable. These two probes use component state. Add TanStack Query when shared server state is required.
- The server and browser Supabase clients use the same publishable project configuration. Production origins must use HTTPS. The app refuses to bundle an invalid key in the public key field.

## Authentication

1. The form submits to a Next server action. The action validates input before calling Supabase. A login or immediately confirmed registration checks claims and returns to the allowlisted dashboard. Passwords stay out of URL parameters and returned action state.
2. Email confirmation and recovery use the [Supabase PKCE flow](https://supabase.com/docs/guides/auth/sessions/pkce-flow). An HTTPS SITE_URL supplies the deployed callback origin. Local development also accepts the initiating loopback origin. The callback exchanges the single-use code using the verifier cookie. It ignores arbitrary redirect parameters and returns a relative redirect with no-store and no-referrer headers.
3. The reset page and action require a verified recovery entry in the token's [authentication methods](https://supabase.com/docs/guides/auth/jwt-fields) within 15 minutes. An ordinary session cannot enter the reset flow. Preserve this claim when customizing Supabase tokens.
4. Next 16 `proxy.ts` verifies claims on matched paths. It forwards refreshed cookie chunks to the current render and the browser, including cache-control headers supplied by [Supabase SSR](https://supabase.com/docs/guides/auth/server-side/nextjs). The dashboard independently calls getUser before rendering account information. Logout signs out the current device.
5. Session cookies use SameSite=Lax, root path and Secure outside loopback. They are readable by the Supabase browser client. Keep untrusted HTML and third-party scripts out of this origin and avoid shared caching of responses carrying session cookies.

## API and storage

`backend/app/main.py` registers the public system probes and the authenticated catalog router under `/api/v1`. Settings validate the PostgreSQL DSN, explicit origins and optional HTTPS Supabase project. Production mode requires HTTPS origins and a dedicated database password. Application logs are JSON and request failures return sanitized errors. Keep access logs free of tokens and query strings at any upstream proxy.

Health reports process availability. Readiness runs SELECT 1 through SQLAlchemy and returns 503 on failure. The SQLAlchemy engine is cached per process and sessions close after each dependency invocation. Alembic uses the same DSN and metadata. The initial revision intentionally defines no business tables. Compose waits for pg_isready, applies migrations and starts Uvicorn. The API container runs as a non-root user.

The private-route dependency in `app/core/auth.py` resolves the key ID against the configured project's [JWKS](https://supabase.com/docs/guides/auth/jwts), with a bounded timeout and cached keys. It requires a verified ES256 or RS256 signature, expiration, project issuer, matching audience and UUID subject. Missing configuration and unavailable signing service fail closed. No shared JWT secret is needed. Identity alone grants no access to a workspace.

Phase 5.1 adds single-owner workspaces, categories, products, balances and movements. Phase 5.2 resolves ownership from the verified subject and provisions workspaces on demand with a unique PostgreSQL constraint. All catalog reads and writes use that scope. Composite foreign keys enforce workspace-scoped references. Product responses include a read-only balance, with null for missing stock. Catalog writes handle constraint conflicts and roll back on failure. See the [catalog API](INVENTORY_API.md) and [inventory database design](INVENTORY_DATABASE.md).

## Future data science

Keep source data and derived datasets out of Git. Later work will validate inputs, define chronological cutoffs, produce features available at prediction time, compare seasonal baselines, StatsForecast and LightGBM, and assess error and interval coverage on rolling backtests. Track runs and versioned artifacts separately from API serving. Planned tools include pandas, NumPy, scikit-learn, SHAP and MLflow. Production inference will consume validated artifacts. Replenishment additionally requires stock and supplier information. Phase 1 only preserves the directory structure.
