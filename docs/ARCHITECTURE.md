# StockPilot architecture

## Service boundaries

The host runs Next.js App Router. The browser uses Next.js for account, catalog and movement operations and calls the versioned FastAPI system routes directly. Compose runs the API and PostgreSQL 17 on its project network with loopback-only host ports. Supabase manages identity. PostgreSQL stores catalog and inventory records.

## Web application

- Server Components in `frontend/app` render the public pages and the authenticated overview. Client components handle form state, appearance, account disclosure, mobile navigation and connection checks.
- `app/layout.tsx` loads Geist and Geist Mono locally and installs next-themes. `app/globals.css` owns shared tokens. Page styles cover each layout. The customized shadcn/ui controls use a Radix Dialog sheet for focus management and dismissal.
- `lib/api.ts` accepts only versioned paths, a response type guard, optional cancellation, an eight-second default timeout and an optional bearer token. It checks HTTP status and JSON shape and rejects redirects. Neither public status request sends a token. Each status is independent and refreshable. These two probes use component state. Add TanStack Query when shared server state is required.
- The server and browser Supabase clients use the same publishable project configuration. Production origins must use HTTPS. The app refuses to bundle an invalid key in the public key field.

## Authentication

1. The form submits to a Next server action. The action validates input before calling Supabase. Login checks claims and the authoritative confirmed user record before returning to the allowlisted dashboard. Signup requires confirmation to be enabled in public provider settings and transitions to a pending verification screen. An unexpected signup session is revoked. Passwords stay out of URL parameters and returned action state.
2. Email confirmation, resend, legacy recovery links and Google sign-in use the [Supabase PKCE flow](https://supabase.com/docs/guides/auth/sessions/pkce-flow). An HTTPS SITE_URL supplies the deployed callback origin. Local development also accepts the initiating loopback origin. The callback exchanges the single-use code using the verifier cookie. It ignores arbitrary redirect parameters and returns a relative redirect with no-store and no-referrer headers.
3. The dedicated recovery endpoint verifies the one-time email token hash with Supabase. A verified OTP recovery session receives an HMAC-authenticated HttpOnly grant bound to its signed subject and session ID, valid for 15 minutes. The reset page and action require the verified grant or a recent signed legacy recovery AMR, plus confirmed identity. The grant uses a private frontend signing key and is cleared on reset success, login and logout. See the [recovery configuration](AUTHENTICATION.md#cross-browser-password-recovery).
4. Next 16 `proxy.ts` verifies claims on matched paths. It forwards refreshed cookie chunks to the current render and the browser, including cache-control headers supplied by [Supabase SSR](https://supabase.com/docs/guides/auth/server-side/nextjs). The dashboard and same-origin inventory proxy independently verify the authoritative confirmed user before accessing private data. The proxy checks the user against verified JWT subject claims before forwarding the bearer. Logout signs out the current device.
5. Session cookies use SameSite=Lax, root path and Secure outside loopback. They are readable by the Supabase browser client. Pending verification and flow cookies are HttpOnly with bounded expiry, and never grant access. Keep untrusted HTML and third-party scripts out of this origin and avoid shared caching of responses carrying session cookies.

Google authorization uses the configured Supabase origin, a restricted authorize path and a PKCE code exchange. Verified identity linking is handled by Supabase. PostgreSQL ownership remains keyed to the verified subject. See [authentication configuration and acceptance](AUTHENTICATION.md) for provider and SMTP requirements.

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


### Phase 7.3 recursive multi-step LightGBM research

`ml/m5/recursive.py` reuses the validated origin history, categorical encoder, deterministic LightGBM configuration and Phase 6 causal sales formulas. Each eligible sampled origin yields one observed next-day label at or before its fold's cutoff. At prediction time, the global model forecasts all series for one calendar day in a single batch. An isolated floating-point buffer for each series receives its own nonnegative prediction, and recalculated sales statistics feed the next step. The original date-aligned history and its observed price snapshot remain fixed. The next target's weekday, day of month, month, ISO week and weekend flag are determined from its date. No later realized price, event or SNAP information enters inference.

`ml/m5/recursive_evaluation.py` verifies the frozen development bundles and both earlier experiment manifests, then trains and verifies native model reloads before reading each fold's scoring labels. It checks matching prediction keys and observed-sales labels across all six methods, recomputes the earlier metric tables, and pools seven-day horizon-group error totals using the shared scoring contract. Separate, Git-excluded `ml/artifacts/m5-lightgbm-recursive/` bundles record the training-only vocabularies, ordered feature schema, native model text, forecasts, metrics, checksums and chart artifacts. Variable runtime measurements remain separate. This is private observed-sales research. Final model selection, holdout scoring and production inference are deferred. See [Phase 7.3](DATA_SCIENCE.md#phase-73--direct-vs-recursive-multi-step-forecasting).

### Phase 7.4 model comparison and diagnostic research

`ml/m5/model_comparison.py` verifies pinned baseline, direct and recursive manifests and their artifact fingerprints, then aligns every forecast against normalized development-only scoring labels using the frozen cohort and fold keys. `ml/m5/comparison.py` extends the shared evaluation contract with separate metric rankings, origin-history intermittency groups, metadata subgroup aggregates, per-series and series-fold diagnostics, and all 15 paired differences. Item-cluster resampling keeps series dates and folds together. The research cohorts remain separate. None of these operations consumes the final holdout or writes to operational inventory.

The optional lightweight control in `ml/m5/comparison_control.py` reconstructs the direct model's eligible complete-label training origins and verifies the recursive model's shared input features and next-day targets match the direct first-horizon rows. A separate native one-step model uses the existing recursive rollout with the matched feature projection. Its predictions and metrics are stored in a separate subdirectory. The original direct and recursive artifacts remain immutable.

The Git-excluded `ml/artifacts/m5-model-comparison/` directories contain deterministic CSVs, charts, generated reports, manifests and supplemental models, with resource telemetry and the inference-cost chart kept separately. Repeated execution verifies output hashes. See [Phase 7.4](DATA_SCIENCE.md#phase-74--comprehensive-forecast-comparison-and-backtesting-audit) for the measured results and methodological boundaries. Selection, tuning and deployment remain future work.

### Phase 7.5 bounded direct LightGBM optimization

`ml/m5/search.py` defines the fixed discrete parameter space, seeded unique candidate identities and sole pooled-MAE selection rule. `ml/m5/search_trials.py` calls the existing direct-model training and inference functions with their unchanged origin-history and complete 28-label sample contract. A sequential per-trial child process fits each fold, reloads the native model, and only then decodes its scoring labels. The child stores predictions, fold training metadata, pooled metric tables, model checksums and separate resource telemetry. Independent prepared development labels verify the published forecasts.

`ml/m5/hyperparameter_search.py` binds the search plan to both cohort manifests, baseline/direct reference fingerprints, dependency versions and feature contract. A local file lock prevents concurrent publication. Verified completed trial directories are immutable, failed trials have explicit records, and an interrupted worker's unpublished directory does not enter the results. Selection uses only diverse development MAE and stable trial IDs for ties. The locked candidate is subsequently fit on lightweight using the same configuration; its scores cannot affect the selection. The search produces a deterministic comparison manifest and summary separately from variable session records and timing figures.

The entire isolated research output lives under Git-excluded `ml/artifacts/m5-hyperparameter-search/`. Both the original frozen experiment directories and the final evaluation holdout remain separate from this workflow. See [Phase 7.5](DATA_SCIENCE.md#phase-75--lightgbm-hyperparameter-optimization-and-experiment-tracking) for the actual configuration, results and research limitations.

### Phase 7.6 final research package and offline inference

`ml/m5/final_audit.py` verifies the pinned cohort, baseline, direct, recursive, model-comparison and hyperparameter-search manifests, aligns their predictions against original normalized development labels and reproduces the previous metrics and optimized candidate selection. It provides cohort-separated evidence across all seven methods. The provisional decision retains MA(28) as the simple champion and trial 13 as the ML challenger.

`ml/m5/final_model.py` builds a final global direct model at the d_1913 development origin using the unchanged complete-horizon training design, feature schema and selected configuration. The fixed eight-day stride yields a latest target of d_1912. It serializes a native LightGBM text model, independently verifies all 2,800 unscored origin forecasts and publishes a checksummed package with decision, model card, baseline configuration, provenance, evidence and a sealed-holdout evaluation protocol. Runtime telemetry is separate. The final fold-independent refit has no independent evaluation score.

`ml/m5/final_inference.py` validates a single already-authorized product/store history, densifies calendar gaps without imputation, reconstructs the original ordered origin features, and derives only deterministic future calendar fields. Its trusted package loader verifies the native model, fingerprint, configuration, training cutoff and identity vocabulary. The default research strategy is MA(28); direct can be explicitly requested. Unknown identities, missing model artifacts and incompatible native predictions fall back to MA(28) only with a complete trailing 28-day observed window. Missing or short trailing history yields an explicit insufficient-data state. Successful outputs contain 28 versioned dates and finite nonnegative fractional observed-sales estimates.

A future FastAPI operation must first verify the authenticated workspace and resource membership, derive its sales observations and canonical base-unit/series mapping from authorized business records, and keep recorded sales distinct from shipments, stock availability and unconstrained demand. Customer identifiers must never be assumed to match M5 research identities. The M5 package requires applicable data rights and independent customer-domain evaluation before any operational use. Model deployment, data access and the future single-use holdout evaluation remain outside Phase 7. See [Phase 7.6](DATA_SCIENCE.md#phase-76--final-forecasting-model-selection-reproducible-artifacts-and-ml-audit).

### Phase 8.1 customer forecasting readiness

The operational database previously lacked a verified customer-sales source. `daily_sales_observations` adds an empty workspace/product/UTC-business-date revision history with exact whole units, a base-unit snapshot, coverage and verification metadata, source reference, workspace-unique idempotency key and predecessor constraint. Corrections append revisions; the latest canonical revision determines readiness even if a correction invalidates a previously verified observation. A product's base unit is protected once sales history exists. The source table is separate from inventory balances, stock movements and procurement.

The authenticated FastAPI `GET /api/v1/forecasts/readiness` operation resolves the verified subject against the product's workspace without provisioning a workspace. It reads only canonical sales observations in the exact trailing 28 completed UTC dates. It returns private no-store readiness, reason codes and coverage counts, with an explicit insufficient-data response until reliable sales are available. No internal business rows or research artifacts are returned. The Next.js proxy and UI remain unchanged.

See [Forecasting foundation](FORECASTING.md) for schema constraints, business-date semantics, secure API inputs, migration verification and the Phase 8.2 ingestion boundary. The Python 3.12 API has no dependency on the isolated ML environment.

### Phase 8.2 customer sales ingestion

The protected Sales History route uses the existing typed same-origin proxy, workspace authorization, shared controls and abortable paged queries. It records daily customer-sales aggregates independently of the inventory ledger. The ingestion service validates exact product and base-unit mappings, completed UTC dates and explicit coverage. CSV validation reads a bounded UTF-8 payload, computes a preview digest and revalidates under ordered product locks at commit. Accepted source batches and newly appended observations commit atomically. Immutable audit history links each imported observation to its batch and row. Manual and correction paths use the same product lock and workspace replay constraints. The existing readiness service reads current revisions and reports eligible days by provenance. No ML imports, remote verification provider or inference service are required. See [Forecasting](FORECASTING.md#phase-82--recording-and-import).

### Phase 8.3 on-demand forecasts

The API uses one read-only PostgreSQL statement for product ownership, base unit and latest daily revisions in the 28-date window. Readiness evaluation and the MA(28) calculation consume those same rows. The existing same-origin proxy validates the response and forwards confirmed sessions. Forecasts have no persistence or ML-service dependency. See the [forecast contract and consistency semantics](FORECASTING.md#phase-83--on-demand-customer-ma28).

### Phase 8.4 controlled challenger

The standard-library module `backend/app/forecast_engine.py` defines a typed engine over a validated input, versioned model metadata, a 28-day projection and reason-coded failures. FastAPI imports only this shared boundary and its pure MA(28) implementation. The separate research process imports the boundary from the repository root. Dependencies flow in one direction. No ML runtime, model volume, RPC, queue, database connection from research or new secrets are needed.

- **Customer path** — confirmed browser session → same-origin proxy → ES256-protected FastAPI operation → owner-scoped PostgreSQL snapshot → readiness → MA(28) or explicit challenger rejection. The API ignores research switches. It never passes customer records to a model loader. No sales, request payloads or predictions are added to logs.
- **Research path** — authorized local operator → explicitly enabled isolated CLI → pinned private package and development fixture → Phase 7 native prediction → exact reference checks → aggregate timing and verification status. Access depends on operator and filesystem permissions. The environment checks prevent accidental execution and confer no API authorization. No listener or public artifact route exists.

Separation keeps native load failures outside the availability path for MA(28). It costs an isolated Python installation and startup time per invocation. Bounded file reads, a fixed cohort, two native prediction threads and one series at a time limit work. This offline tool has no process-level memory ceiling or timeout. Any future worker would need service authentication, restricted artifact access, tenant-scoped inputs, explicit CPU and memory quotas, deadlines, concurrency limits, monitoring and independent deployment approval. See [model compatibility](DATA_SCIENCE.md#phase-84--challenger-compatibility) and [strategy semantics](FORECASTING.md#phase-84--controlled-challenger).

### Phase 8.5 forecast workspace

The protected Next.js page checks the confirmed session before rendering the dashboard shell. The catalog picker and forecast use the private no-store proxy. Only the server resolves a product's workspace from the verified subject. The UI has no model selector, ML dependencies, forecast writes or persistent customer cache. Keyed report mounts and abortable reads prevent late responses replacing another product's report. The [dashboard contract](FORECASTING.md#phase-85--demand-forecasting-dashboard) describes the single-statement snapshot, limits and verification.

### Phase 8.6 snapshot boundary

The dashboard requests a bounded history projection on the MA(28) operation. One PostgreSQL statement scopes the product to its owner, selects the base unit and retrieves the highest revision per business date in the 28-day window. All response components use that materialized result. Product search, sales editing and subsequent refreshes have independent snapshots. A refresh sees corrections committed before its SELECT. No event stream or automatic background synchronization is implied. Deploy this backwards-compatible API before the dashboard client.

### Phase 9.1 planning evidence

The [readiness service](REPLENISHMENT.md) consumes the Phase 8 effective-window reader and eligibility evaluator inside a fresh PostgreSQL repeatable-read, read-only transaction. It uses the verified subject directly and never provisions workspaces. The inventory ledger and purchasing workflow remain the sole sources for physical balances and purchase receipts. No operational ML dependency, background worker, policy store or UI is added.

### Phase 9.2 supplier planning

The [policy service](REPLENISHMENT.md) persists owner decisions separately from mutable supplier terms and derived supply. Approval resolves the workspace from the verified product owner, locks the active supplier then the product in terms-maintenance order, checks current terms and expected revision, and appends one revision in the catalog transaction. Different supplier choices serialize on the same product. Neither supplier terms nor orders change.

The three reads use independent read-only repeatable snapshots. Readiness combines the latest revision with product, balance, effective sales, selected terms and the same reconciled receipt query used for the inbound schedule. Fetch readiness again after changes. Never stitch separate responses into one atomic planning decision. The typed browser client uses the inventory proxy, existing origin checks, response guards and server-side session forwarding. No new dependencies, auth flow or dashboard.

### Phase 9.3 periodic review

Readiness and recommendations share `collect_evidence`. One fresh, owner-scoped read-only repeatable snapshot returns the assessment, latest approval, schedule and effective history. The recommendation service checks eligibility, projects the existing MA(28) window and validates dates. Its pure calculation accepts a date, exact daily fraction, physical count, approved policy and reconciled lines. It has no database or network dependency. Only the typed result crosses the authenticated inventory proxy. [Timing rules and limitations](REPLENISHMENT.md#phase-93-periodic-review) apply to all callers.

### Phase 9.4 exposure and simulations

The browser loads the coverage panel on demand from Product details. Its typed client uses the allowlisted inventory proxy and existing session and origin checks. Both the browser-facing proxy and backend cap simulation bodies at 8 KiB. Sales and simulations share the existing streaming JSON input validator.

`get_exposure` obtains one Phase 9.3 assessment with full-horizon date validation. It reuses the exact daily expectation, policy revision and original inbound lines. `project` constructs a fresh arrival calendar and 28 end-of-day records for each case. `compare` subtracts paired baseline summaries. Neither function accesses the database. Replayed POST requests recompute against current evidence. No new dependencies, workers, stored scenario state or model artifacts. See [coverage semantics](REPLENISHMENT.md#phase-94-deterministic-coverage).

### Phase 9.5 planning workspace

The protected App Router page verifies the dashboard session. The shared catalog picker requests active matches. Deep links first resolve the supplied product through the authenticated catalog. The same-origin inventory proxy and FastAPI still enforce session, ES256 subject, workspace ownership, resource scope, body size and write origin. No workspace overrides, stored simulations or direct database access from the client.

The product-keyed workspace reads one exposure envelope. It contains readiness, the approved policy, inbound schedule, recommendation and projection, avoiding separate fan-out reads. Policy PUT uses expected revision and supplier timestamp, then reloads. Simulation POST replaces the complete report from a single REPEATABLE READ transaction. The form retains local drafts and names only. Product switches abort reads and comparisons, draft changes invalidate results and a UTC rollover withholds stale evidence. Search, approvals and independent requests have separate snapshots. See the [workflow and measurement notes](REPLENISHMENT.md#phase-95-replenishment-intelligence).

### Phase 9.6 integration boundary

The [integration audit](REPLENISHMENT.md#phase-96-integration-audit) verified the existing design. Keep the policy approval transaction separate from read-only comparisons. Preserve the owner and product checks and one dated snapshot for every set of alternatives. Future integrations must keep hypothetical arrivals separate from recorded receipts and must not treat a recommendation as purchasing authorization.

### Phase 10.2 Public boundary

Next prerenders `/demo`. Local React state selects a step. The page imports no authenticated client, fixtures, credentials, datasets or prediction runtime. The only chart asset is a cropped synthetic test result. Normal sign-in is required after leaving the tour for the application. Dashboard protection and the inventory proxy are unchanged.

The landing calculator at `/#demo` uses a separate synthetic lead-time example. Links pass no scenario parameters between the two pages. The tour displays a fixed policy and coverage comparison without loading the interactive chart runtime. Browser tests monitor both pages for private requests, writes and external origins.

The fixed values follow the [isolated example](REPLENISHMENT.md#phase-95-verification). The 28 days total 238 units, giving 8.5 per day. The target is 11 × 8.5 + 15 = 108.5. Subtracting 76 physical units and 24 confirmed inbound leaves 8.5. A minimum of 19 and packs of six yield 24 suggested. Baseline ends at 76 + 24 − 238 = −138. The alternative delays the day-four receipt to day nine, adds a hypothetical 24 units on day five and increases expected sales by 20%. Both arrivals remain in the window, so day 28 ends at 76 + 24 + 24 − 285.6 = −161.6. These are illustrations, never orders or live estimates.

### Phase 11 deployment handoff

- Configure frontend `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `SITE_URL` and server-only `STOCKPILOT_RECOVERY_SECRET`. Configure backend `ENVIRONMENT`, `DATABASE_URL`, `CORS_ORIGINS`, `SUPABASE_URL`, `SUPABASE_JWT_AUDIENCE` and `LOG_LEVEL`. Keep `POSTGRES_PASSWORD` with Compose when applicable. Use managed secrets and separate production credentials.
- Configure Supabase Site URL, exact callback allowlist, email confirmation, Google OAuth, SMTP and [token-hash recovery](AUTHENTICATION.md). Verify actual delivery and cross-device recovery with authorized accounts.
- Provision private PostgreSQL with TLS and tested backups. Verify Alembic history, apply migrations once through `0007_replenishment_policy` and check drift. Deploy FastAPI and Next.js over HTTPS with matching origins. Keep research artifacts and test fixtures out of deployments.
- Verify public read-only navigation, ES256 authentication, workspace isolation, private cache headers, same-origin checks, logout and session expiration. Check that Settings shows only the signed-in account and its authorized workspace. Monitor readiness, API errors, latency and database capacity with redacted logs. Confirm rollback and restore procedures.
- Before publishing the URL, complete hosted owner acceptance and manual keyboard and screen-reader checks on desktop and mobile. No hosting or production approval is implied by local results.
