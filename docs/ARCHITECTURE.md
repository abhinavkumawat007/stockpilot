# StockPilot architecture

## Service boundaries

The host runs Next.js App Router. The browser uses Next.js for account, catalog and movement operations and calls the versioned FastAPI system routes directly. Compose runs the API and PostgreSQL 17 on its project network with loopback-only host ports. Supabase manages identity. PostgreSQL stores catalog and inventory records.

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

### Catalog access from the web

The protected `/dashboard/inventory` Server Component uses the existing dashboard session check. The Products and Categories Client Components fetch the same-origin `/api/inventory/` route with session cookies. Next proxy refreshes those cookies when needed. The route handler verifies Supabase claims before it reads the access token and attaches that token to the request to FastAPI. The browser does not construct this bearer request. FastAPI verifies the signature and resolves workspace ownership from the token subject for every catalog operation. The workspace GET provisions the signed-in subject's workspace on first use and returns it on subsequent requests.

The handler allowlists HTTP methods and paths, verifies resource ID format, and accepts JSON writes up to 32 KiB. POST, PATCH and DELETE require an exact Origin match with `SITE_URL`, with an initiating loopback origin allowed for local use when `SITE_URL` is unset. Authenticated responses are private and use `no-store` on both sides of Next.js. Configure `NEXT_PUBLIC_API_URL` so the Next.js server and browser can reach the API. The browser uses that URL for public health probes.

The client treats 401 as an expired or invalid session and reloads the login page. Catalog conflicts and missing records expose a small set of safe messages, validation failures ask the operator to check submitted fields, and service failures expose retry. FastAPI remains the authority for SKU uniqueness, category references, base-unit changes and workspace scoping.

TanStack Table holds the UI query state while FastAPI performs sorting, filtering and pagination. Next forwards the page and page size alongside the selected filters. The browser discards superseded reads and rechecks page bounds after catalog mutations. Editing uses explicit DTOs and sends costs as strings. The overview fetches its dedicated aggregate endpoint independently of catalog pagination.

The local frontend and API use the same public Supabase origin from their respective server configurations. The running API image needs to be rebuilt after changes to routes or migrations. A successful readiness response verifies PostgreSQL communication. Use OpenAPI to check route availability and the configured public JWKS endpoint to check verifier connectivity. See the [local startup and inventory troubleshooting instructions](../README.md#troubleshooting-and-production-safeguards).

### Stock posting and history

The Inventory workspace sends opening counts and stock changes through explicitly allowlisted routes on the same proxy. The proxy keeps the original JSON numeric representation for FastAPI validation. The client previews a balance using integer arithmetic, and FastAPI verifies available stock under lock. When a response is lost, the dialog can retry the same request. In the same browser tab, session storage retains a request fingerprint and key so reentering the same details after a reload can recover the original result. The UI refreshes catalog balances after a confirmed response.

FastAPI resolves the workspace and actor from the authenticated subject in the posting transaction. A transaction-scoped lock coordinates retries by workspace and posting key. A product row lock coordinates archival, initialization and ordinary postings for that product. A known balance is read under lock. PostgreSQL commits the appended movement and the updated projection together.

History is a server-paginated inventory view with workspace and product scopes. Review the immutable movement for its posted balance, timestamps, actor and evidence. Displayed product metadata comes from the current catalog. See [ledger and reconciliation](INVENTORY_DATABASE.md#ledger-and-reconciliation) and the [stock movement API](INVENTORY_API.md#stock-movements).

### Purchasing

The protected Suppliers and Purchase Orders pages share the dashboard shell and the same-origin inventory proxy. The proxy allowlists supplier, order, association and receipt actions. Draft orders store exact decimal cost and unit snapshots. Order status and cancellation audit fields track commercial commitments, while stock changes only through receipt posting.

Receiving uses one caller-owned transaction. FastAPI resolves the verified workspace, serializes the receipt key, locks the order and its lines, and locks affected products in UUID order. The shared stock movement service appends the physical receipt movements while holding those locks. The receipt lines, stock projections, received quantities and order status commit together. The original receipt is recoverable by retrying with the same key after a lost response. The browser can recover the key from a fingerprint stored in the same tab. See [supplier and purchasing records](INVENTORY_DATABASE.md#supplier-and-purchasing-records).

## Live dashboard overview

The overview keeps its protected server page and shared shell. A verified user ID keys the live client component. The Next.js inventory proxy allowlists only GET for `dashboard/overview`, verifies claims, forwards the bearer server-side and validates the typed response. FastAPI resolves the existing authenticated workspace, including first-use provisioning. The SQL statement takes that resolved workspace ID as its sole scope. The tenant-scoped joins include workspace IDs at every resource boundary. Private responses use `no-store` end to end.

One SQL statement after workspace resolution uses an active-stock CTE, a left join to recorded balances, conditional counts, grouped integer-string sums, an outstanding-line `EXISTS` predicate and a five-row movement CTE. Only those recent movements are joined to current product metadata and optional procurement references. Under PostgreSQL Read Committed the statement uses one snapshot for all returned aggregates. Concurrent transactional receipts and movements therefore cannot return a mixture of pre-commit and post-commit balances and order status. [PostgreSQL transaction isolation](https://www.postgresql.org/docs/17/transaction-iso.html)

Existing workspace and product indexes, the balance primary key, movement time index, order line indexes and unique receipt-to-movement index support the query. No migration or cache was required. A populated isolated fixture's `EXPLAIN (ANALYZE, BUFFERS)` used indexed lookups and the movement workspace/time index; the history limit returned five rows. The statement took 0.305 ms in that small local fixture. This measurement has no production-scale latency guarantee.

The client reads a fresh snapshot on mount, explicit refresh, visibility restoration and back-forward cache restoration. The existing abortable read hook drops superseded responses and clears displayed data on refresh. Its result is local to the keyed component. The existing request helper navigates to login on 401, discarding the client route cache. Health and readiness remain independent public service probes. The protected dashboard never imports Dashboard Lab fixtures.

See the [dashboard API contract](INVENTORY_API.md#dashboard-overview) for coverage and exact units. The ledger can reconcile recorded stock changes, but complete historical catalog membership, thresholds, purchase states and reporting snapshots cannot be reconstructed reliably for all comparison dates. Live KPIs omit comparisons and sparklines. Demand Intelligence, Stockout Risk and Replenishment Insights retain unavailable states until their separate pipelines and validated models supply data.

## Phase 5.7 security and integration audit

The audit exercised the 35 private OpenAPI operations, missing and expired bearer tokens, ownership resolution, foreign resource lookups and mutations, cross-workspace references, strict numeric and field validation, literal-search SQL binding, and the browser proxy's origin, path, content type and size restrictions. ES256 and RS256 signatures were exercised with disposable signing keys. Invalid algorithms, unknown key IDs, issuer, audience, subject, signature, expiry and future validity claims were rejected. The normal project's public JWKS returned HTTP 200 with ES256 keys. Production credentials were kept out of committed environment files and checked against emitted browser JavaScript.

Private success, error and protected redirect responses now explicitly carry `Cache-Control: private, no-store`. The API preserves the `WWW-Authenticate` challenge. The unexpected-error middleware keeps handled request failures from propagating raw diagnostics to the HTTP server's exception log. SQLAlchemy's database engine hides bound parameter values. Existing service transactions handle rollback before the sanitized response is returned.

Security boundaries remaining for deployment include the lifetime of a previously issued valid bearer token after logout, cached signing-key rotation, and the application-level workspace authorization model. Supabase session termination revokes refresh access while issued access tokens can remain valid until expiry. The verifier's public key-set cache is configured for 300 seconds. Immediate revocation requirements would need a separate authenticated session check. [Supabase session documentation](https://supabase.com/docs/guides/auth/sessions) and [signing key rotation](https://supabase.com/docs/guides/auth/signing-keys)

The database uses scoped API queries and composite relationship constraints. PostgreSQL row-level security and a separately restricted production runtime role are future deployment work. Keep direct database access private and restrict runtime permissions, especially ledger updates and deletes. Apply deployment-level request-rate and body-size limits to the direct API. The existing 32 KiB body cap applies to the cookie-authenticated proxy. Browser CORS restricts cross-origin response access, and direct API calls still require a verified bearer. Configured-secret and key-shaped-literal checks cover current tracked files and the emitted browser assets. They are scoped checks and do not establish a complete historical secret or dependency audit.

### Query performance

The isolated query review used two synthetic workspaces, each with 2,000 products, 20,000 movements, 200 orders and 10,000 order lines. Queries used actual service functions, existing indexes and bound parameters. The results below report the sum of local `EXPLAIN (ANALYZE, BUFFERS)` execution times for the statements in each service operation, excluding identity verification, workspace lookup, HTTP and serialization. Page size was 50. Receipt history used a smaller browser-test order with two receipts.

| Operation | SQL statements | Execution time |
| --- | ---: | ---: |
| Product list | 2 | 1.484 ms |
| Literal product search | 2 | 2.039 ms |
| Movement history | 2 | 3.961 ms |
| Supplier list | 2 | 0.023 ms |
| Supplier product terms | 3 | 0.470 ms |
| Purchase order list | 2 | 0.592 ms |
| 50-line purchase order detail | 1 | 0.157 ms |
| Receipt history | 4 | 0.027 ms |
| Dashboard snapshot | 1 | 1.666 ms |

Order detail initially performed two independent reads, permitting a concurrent receipt to mix a prior order status with later quantities. The final query materializes its header once and joins the order lines in the same statement. An intermediate joined plan repeated the cost subquery 50 times over a 50-line order and took 0.749 ms. The final plan executed that aggregate once. The exact decimal total and all line fields share a statement snapshot.

List query counts are independent of the number of displayed rows, and receipt items are batched. The order list uses a correlated SQL aggregate for the bounded page. The movement index supports ordered workspace history and the overview limits the movement join to five rows. The synthetic plans used the existing unique workspace/product/order constraints and workspace indexes. Counts and grouping may scan matching tenant records, and case-insensitive substring search and deep offset pagination will need reassessment at larger scale. The measurements justified retaining the existing indexes. They are local plan timings and do not establish production latency.

## Data science handoff

Phase 6 will introduce dataset preparation separately from operational inventory. Preserve dataset versions and provenance in the existing ignored data directories. Each prospective import needs an explicit workspace scope, source dataset identity, external item and location identifiers, observation date, base unit, quantity, ingestion provenance and completeness information. Use stable internal product UUIDs through a validated mapping from source identifiers. SKU and product names are editable display metadata. Unknown or ambiguous mappings should remain unresolved until reviewed. A mapping version and unit contract are necessary for reproducible evaluation. M5 can support isolated sales research, with any association to real workspace products requiring explicit mapping and authorization.

Phase 6.1 adds the standalone `ml/m5` inspection utilities and a separately pinned ML environment. They read local raw CSVs in bounded chunks, retain observed source identifiers, record file fingerprints and write local JSON quality and subset reports. The [M5 acquisition and inspection notes](DATA_SCIENCE.md) document the source, permitted research use, completed actual-data acceptance and memory measurements. The research pipeline uses neither the operational PostgreSQL connection nor authenticated business APIs.

Keep three concepts distinct throughout the future pipeline.

- Recorded sales describe fulfilled customer transactions or reliable dated sales aggregates, with documented treatment of returns and cancellations. Record zero sales only where the source establishes a complete observation.
- Stock shipments describe physical inventory leaving the workspace. They may represent sales, transfers, waste or other adjustments. Current movement data alone cannot identify customer demand.
- Unconstrained demand is an estimate of customer intent, potentially censored by stockouts. It requires availability evidence and explicitly described assumptions. Missing sales or availability must remain unknown until suitable evidence exists.

Dates in source datasets should retain their business-date and timezone definitions. Operational movement occurrence and posting timestamps, recorded opening baselines, supplier terms and procurement receipts can become separate, timestamped inputs for future features. Availability inferred from current stock requires historical evidence. Prevent leakage by storing the dataset version, observation cutoff, feature construction cutoff and each chronological evaluation window.

Future model artifacts should identify the training data and mapping version, model and evaluation method, target definition and base unit, chronological cutoff, generation timestamp, forecast horizon and per-product predictions. Prediction intervals must carry their supplied bounds and coverage assumptions. Evaluation and forecast records should be separable from customer transaction history and scoped to the authorized workspace. Models produce analytics records with traceable provenance. Operational writes remain under the established inventory API and ledger transactions.

Demand Intelligence can consume validated historical sales and separately labeled forecasts using the existing typed chart contracts. Stockout Risk additionally needs availability, forecast horizon and expected incoming inventory. Replenishment requires those inputs plus documented service or safety-stock policy, current stock, outstanding order quantities and supplier lead times. Current reorder thresholds describe a stock classification rule. Supplier lead-time observations can be derived from recorded order and delivery dates when complete. Future recommendations should identify their assumptions and model version and remain distinct from posted purchases and physical receipts.

Keep source data, derived datasets and artifacts outside Git. Later work will compare seasonal baselines, statistical methods and LightGBM on chronological rolling backtests using appropriate metrics and uncertainty evaluation. The existing Phase 4 frontend contracts reserve the model and data availability boundaries. Phase 5.7 ends with documentation of these interfaces and requirements.

### Phase 6 research pipeline and future Datasets workspace

The [integrated M5 research pipeline](DATA_SCIENCE.md#phase-66--end-to-end-development-pipeline-and-final-audit) publishes independent lightweight (20-series) and diverse (100-series) development-only bundles from the validated local source. Their manifests identify source and artifact SHA-256 fingerprints, immutable selected identifiers, feature schema, forecast-origin availability and chronological fold boundaries. Raw and generated data are outside Git and outside the runtime backend build context. The optional exploratory reports and all model-facing artifacts belong to the private research environment. Competition data use remains subject to the accepted noncommercial research and access restrictions documented in the data science notes.

A future Datasets workspace can expose authorized dataset metadata and version status, with a dataset ID and version bound to a workspace, source/license record, content fingerprint, validation result, original item/store mapping, date coverage, timezone, base units and completeness. Treat ingestion, mapping and observation validation as explicit versioned steps before features become eligible for training or display. Store observation types and origin cutoffs alongside the feature schema and chronological evaluation protocol; sales labels and future forecasts must have separate roles. Workspace membership and resource-level authorization must protect metadata and data access. Dataset content and derived research assets require storage and access policies consistent with their licenses. The completed Phase 6 implementation provides only local research contracts; production dataset transfers, upload endpoints and integration with inventory remain future functionality.

### Phase 7.1 experimental forecasting and scoring

Phase 7.1 introduces private baseline model functions in `ml/m5/baselines.py` and a reusable scoring and aggregation contract in `ml/m5/evaluation.py`. `ml/m5/baseline_evaluation.py` verifies the exact frozen development bundle fingerprints and lineage, loads each fold's dated historical sales through its origin and constructs 28 forecast-date keys. All four baseline forecast arrays are materialized before the separate scoring labels for that origin are loaded. The baseline reader projects sales quantities and identity/date keys only; the historical feature artifact retains the Phase 6 availability contract for future models. The scoring module checks exact cohort/model/fold and series/origin/date/horizon coverage before attaching original Int64 observed labels, and pools observation-level errors across consistent validation rows. Fractional Float64 predictions are retained.

Immutable experimental model outputs, metric summaries, forecast comparison figures and deterministic provenance manifests are stored under the ignored `ml/artifacts/m5-baselines/` directories. Variable execution telemetry is stored separately. The frozen cohorts, model and metric contracts and measured results are documented in [Phase 7.1](DATA_SCIENCE.md#phase-71--fixed-origin-baseline-forecasting-and-evaluation). Later models can reuse the fixed-origin folds and scoring keys, enforcing information availability at every training and forecast origin. Forecast metrics and predictions are private research artifacts under the M5 research-use terms, separate from StockPilot's operational data and production API. Model-specific training and final holdout evaluation remain future work.

### Phase 7.2 direct multi-horizon LightGBM research

`ml/m5/direct.py` constructs a bounded origin-history context and supervised sample blocks containing one series, one historical forecast origin and the subsequent 28 target horizons, with the entire target block through the outer fold's cutoff. The shared Phase 6 causal sales-history formulas now support origin-inclusive windows for this research model while retaining the original one-step feature definitions. Training examples use a fixed eight-day origin stride, native category dictionaries fitted only on eligible training identities, deterministic target-date calendar fields and historical price observations with preserved missingness. The forecast input varies horizon/date fields over 28 rows while retaining the origin's historical covariates. Future realized sales, prices and precomputed target-date rolling or lag features stay outside that input contract.

`ml/m5/lightgbm_evaluation.py` fits exactly one native LightGBM CPU regression model per cohort/fold, with fixed parameters and rounds and no scored validation early stopping. It generates and verifies the complete forecast before loading scoring labels; the frozen baseline artifacts are verified and compared using the same `ml/m5/evaluation.py` scoring contract. Models use native text serialization and training-only categorical vocabularies. Model files, manifests, private predictions, comparisons, importance and plots live in ignored `ml/artifacts/m5-lightgbm/` directories. The environment, feature availability, training row counts and actual mixed validation results are documented in [Phase 7.2](DATA_SCIENCE.md#phase-72--lightgbm-direct-multi-horizon-forecasting). The research library and model artifacts remain independent of the FastAPI runtime, and deployment, model selection and final holdout evaluation remain future work.
