# Customer forecasting foundation

Phases 8.1 and 8.2 provide workspace-scoped daily customer-sales recording, CSV import, correction history and forecast-readiness checks. The authenticated MA(28) endpoint now serves eligible products on demand. See the [Phase 8.3 contract](#phase-83--on-demand-customer-ma28). Phase 7's offline research artifacts remain in the isolated ML environment.

## Operational data audit

The original PostgreSQL schema at revision `0004_purchasing` contained the following operational records.

| Source | Meaning for forecasting |
|---|---|
| Products, categories and inventory balances | Internal product identity, base unit and current recorded stock. No sales history is implied. |
| Opening stock and receipts | Inventory initialization and inbound stock, including purchase order deliveries. |
| Shipments | Recorded outbound inventory quantities. A shipment can represent a customer sale, transfer, disposal or another movement; the ledger does not identify verified customer sales. |
| Adjustments | Corrections to physical stock. |
| Suppliers, purchase orders and receipts | Procurement commitments and deliveries. |
| Historical stock movements | Auditable physical stock events, with optional transaction references and reasons. No complete customer-sales coverage or dependable sales provenance is recorded. |

A shipment reference alone cannot certify a customer sale. Inventory history cannot establish unconstrained demand, historic selling prices or lost sales. Absence of a movement cannot establish an observed zero-sales day. The existing schema therefore lacked a trustworthy daily-sales source.

## Forecasting domain

A customer series belongs to an authenticated workspace and an internal product UUID. There is currently no store/location dimension. Product base units define whole-unit recorded sales. Customer identifiers have no relationship to the M5 item/store identifiers.

The first business-date policy is **UTC**, consistent with the existing application timestamp contract and the absence of a workspace timezone setting. A business date is the UTC calendar day from midnight inclusive to the next midnight exclusive. A requested forecast origin is the final completed business date of the requested history window. The default is yesterday in UTC; the current day and future days are invalid. The trailing window contains the origin and its previous 27 calendar dates. The forecast horizon is fixed at 28 future dates.

Phase 8.1 evaluates the currently verified coverage of this window. An explicitly historical origin is a window end date, and readiness is not a historical as-of backtest. A later backtesting or prediction service must establish the actual information availability time, including late imports and corrections, before using a historical origin. Future timezone support must be an explicit versioned business-date policy; no source-local date may be silently relabeled UTC.

The data contract distinguishes:

- A complete verified observation with zero units records a genuine zero-sales day.
- An absent date has no observation and is missing.
- Partial coverage cannot establish a complete daily total, even if a partial quantity or zero is present.
- Unknown coverage carries a null quantity. An unknown or unaudited source cannot establish a verified observation.
- Historical integer sales quantities support eventual finite fractional expected forecasts. Observed sales remain distinct from unconstrained demand.

## Additive daily-sales history

Revision `0005_daily_sales` adds `daily_sales_observations`. It does not backfill sales from existing business tables. At Phase 8.1 acceptance the new table was empty. Phase 8.2 adds authorized ingestion.

Each record is a revision of a canonical product/day aggregate, with:

- Composite primary key `(workspace_id, product_id, business_date, revision)` and a restrictive composite foreign key to the product in the same workspace.
- UTC business date/timezone, recorded base-unit snapshot, nullable exact integer quantity and coverage status (`complete`, `partial`, `unknown`). Complete requires a quantity; unknown requires null. Quantities are limited to the existing safe integer range from zero to 9,007,199,254,740,991.
- Provenance kind (`customer_sales_report`, `customer_sales_events` or `unknown`) and optional source reference. Verified provenance requires a known customer-sales source, a nonblank reference, a same-workspace verified actor and a verification timestamp at or after the close of the date and no later than insertion. No unknown source qualifies.
- Workspace-unique idempotency UUID and canonical 64-character lowercase hexadecimal request hash. The ingestion service replays the original accepted revision for an identical key/payload and rejects conflicting reuse.
- Revision 1 has no predecessor or correction reason. A later revision must link to the immediately preceding revision for the same workspace/product/date and has a nonblank correction reason. The composite self-reference and primary key prevent predecessor gaps and forks. A database trigger rejects updates and deletes. The current observation is the highest revision, including an incomplete or unverified correction, so stale verified revisions cannot mask a later uncertainty.
- Database-generated creation time. The primary key covers the scoped date-range and latest-revision lookup; a separate workspace-idempotency uniqueness constraint supplies its index. No speculative indexes or new location table were added.

The append-only daily table stores aggregates and their provenance reference. Phase 8.2 retains accepted uploaded daily-sales reports in immutable import batches. A source reference must identify the protected original source/version and its product mapping; it must not be a stock movement ID presented as proof of a sale. Individual raw transaction/event ingestion remains deferred.

The product base unit cannot be changed through the catalog once a daily-sales observation exists, just as already-recorded inventory and purchase orders protect their units. Readiness also checks the recorded unit against the current product. Ingestion locks the same workspace/product row before validating and appending a revision. Database constraints prevent cross-tenant product or verifier links. The write path requires an authorized owner and an explicit declaration of source and coverage. Independently establishing the underlying commercial data's reliability requires an external verification workflow.

## Authenticated read-only API

```http
GET /api/v1/forecasts/readiness?product_id=<product-uuid>&forecast_origin=2025-01-28
Authorization: Bearer <Supabase access token>
```

`product_id` is required. `forecast_origin` is optional and accepts canonical ISO YYYY-MM-DD only. Unknown query parameters, including a workspace override, are rejected. Invalid dates, current/future origins and malformed parameters return 422. A verified UUID subject is resolved by the existing Supabase JWT dependency. The query joins the product to its owned workspace and then scopes the observation lookup by both workspace and product. A missing product and a foreign product yield the same 404. The GET does not provision a workspace, write any records, access stock quantities or expose individual sales observations or source references. Authentication, validation, successful responses and errors use `Cache-Control: private, no-store`.

The response includes `product_id`, `forecast_origin`, `business_timezone` (UTC), `status` (`ready` or `insufficient_data`), `required_history_days` and `forecast_horizon_days` (both 28). It reports `verified_days`, `missing_days`, `incomplete_days`, `unverified_days`, `unit_mismatch_days`, `invalid_days`, `coverage_start` and `coverage_end`. Coverage boundaries are the earliest and latest usable dates within the requested trailing window, null when no usable dates exist. They do not imply continuous coverage. Counts classify dates exclusively: absent dates, invalid records, incomplete coverage, unverified provenance, incorrect units, or usable verified observations.

| Readiness case | Status and reason |
|---|---|
| All 28 consecutive dates complete and verified, with matching base units | `ready`; empty reason codes, next action `none` |
| No observations in the required window | `insufficient_data`; `sales_history_unavailable`, next action `import_verified_sales` |
| Some dates missing | `insufficient_data`; `missing_dates`, next action `import_verified_sales` when only dates are missing |
| Partial or unknown coverage, unverified provenance, mismatched units or invalid observations | `insufficient_data`; applicable `incomplete_coverage`, `unverified_provenance`, `unit_mismatch` or `invalid_observation` codes, next action `resolve_sales_observations` |

Multiple applicable reasons may occur across dates. A complete window of verified zero-sales observations is ready, but a newly created product, even with 28 days of inventory movements, remains insufficient. Archived products can be inspected for history coverage; readiness itself neither runs a forecast nor authorizes a later prediction.

Phase 8.2 exposes readiness through the same-origin inventory proxy and Sales History interface. The response adds user_attested_days and recorded_verification_days; their sum is verified_days (eligible days under the coverage policy).

## Research and production separation

M5 Forecasting Accuracy data are official competition research observations, with noncommercial use restrictions documented in [DATA_SCIENCE](DATA_SCIENCE.md). Existing models and datasets remain private Git-ignored research artifacts. M5 results do not demonstrate performance for StockPilot customer inventory. Commercial model/data rights, reliable customer-specific data, independent chronological evaluation, identity mapping, missing-data handling, bias and domain-shift monitoring are required before actual predictive deployment. The API has no LightGBM or research environment dependency, does not read the final evaluation holdout and never uses M5 to populate customer records.

## Phase 8.1 migration and verification

The normal local database was inspected at `0004_purchasing`. Upgrade and rollback of an empty sales table, preservation of existing inventory rows, refusal to downgrade a nonempty sales table, composite foreign keys, quantity/date/source constraints and metadata consistency were verified using disposable PostgreSQL 17.

Only the local API container was rebuilt after isolated tests passed. Alembic reported `0005_daily_sales (head)`; its check reported no new upgrade operations. Read-only counts and aggregate row fingerprints for all 11 existing business tables matched before and after migration. The new table contains zero rows. Live health and readiness returned 200, the OpenAPI route declares authentication, and an unauthenticated readiness request returned HTTP 401 with private, no-store caching.

- Backend full regression suite: **90 passed**, including eight new readiness, security and database cases, against a network-isolated PostgreSQL 17 test container.
- Frontend existing inventory Chromium suite: **6 passed** against a separate disposable API/PostgreSQL instance with a local ES256 test provider. ESLint passed with the existing TanStack React Compiler warning; strict TypeScript and production build passed. The first sandboxed build stalled and was interrupted; the normal local-process retry passed.
- ML regression suite: **168 passed**. No research pipeline, model, dependency manifest or holdout data was changed.
- No real hosted-account session was used for the new endpoint; authorization and tenant isolation were exercised with the existing signed ES256 fixture. The normal database received no test records.

## Phase 8.1 reproduction

From the repository root, the backend tests can be reproduced entirely in a disposable, network-isolated stack.

```bash
docker build --target test -t stockpilot-phase81-test ./backend
docker run --rm -d --name stockpilot-81-postgres-test --network none \
  --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_DB=stockpilot_test -e POSTGRES_USER=stockpilot_test \
  -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine

docker exec stockpilot-81-postgres-test pg_isready -h 127.0.0.1 -U stockpilot_test -d stockpilot_test
docker run --rm --network container:stockpilot-81-postgres-test \
  -e INVENTORY_TEST_DATABASE_URL=postgresql+psycopg://stockpilot_test@127.0.0.1/stockpilot_test \
  stockpilot-phase81-test python -m pytest -q
docker stop stockpilot-81-postgres-test
```

Wait for the disposable database readiness check before running pytest. The existing browser test stack is described in [README](../README.md#test-the-inventory-workspace-end-to-end). Run `npx playwright test --config tests/inventory/playwright.config.ts --browser chromium inventory.spec.ts` against that isolated stack. The ML suite runs with `ml/.venv/bin/python -m pytest ml/tests -q -W error::FutureWarning`. Frontend checks run from `frontend/` with `npm run lint`, `npm run typecheck` and `npm run build`.

## Phase 8.2 — Recording and import

Open **Sales History** in the protected dashboard or visit `/dashboard/sales`. The product selector searches existing catalog names and SKUs, displays the exact product UUID and base unit, and includes archived products for historical corrections. Date filters and search apply to the current-revision table. The readiness card uses the selected product and an independently adjustable completed UTC origin. Recording, importing or correcting refreshes both views.

### Coverage and attestation

A complete daily observation carries an exact nonnegative integer quantity, including explicit zero. Partial coverage supports a known partial quantity or null; unknown coverage requires null. Dates with no observation remain missing. Customer-sales reports/events are declared source types. An owner can explicitly attest to complete coverage of a known customer-sales source. StockPilot records the actor, UTC verification timestamp, internal source identifier and optional non-sensitive supplied source reference. Valid formatting alone confers no verification. The UI labels new eligible records **User-attested**, distinguishes legacy **Recorded verification**, and marks other records **Unverified**. There is no independent transaction reconciliation or external signature verification.

The existing readiness policy accepts complete, matching-unit observations with qualifying provenance. User attestation is an explicit authorized contribution to that policy. Historical readiness uses the latest effective revisions at query time. An origin is a coverage-window end date, rather than a point-in-time reconstruction. Correcting a day to incomplete or unverified coverage immediately removes it from eligible days. Explicit zero observations remain eligible when complete and attested. Inventory balances and movement history are independent of these writes.

### CSV format

Download the empty header template from the import dialog. Submit one UTF-8 CSV with exactly the following ordered header (an optional UTF-8 BOM is accepted).

```csv
product_id,business_date,base_unit,units_sold,source_kind,source_reference,coverage_status,attested
```

| Column | Contract |
|---|---|
| product_id | Internal catalog UUID in the signed-in workspace. Locate it by selecting the product in Sales History. Unknown and foreign IDs receive the same feedback; no product is automatically created. |
| business_date | Canonical YYYY-MM-DD and completed UTC date. |
| base_unit | Exact current catalog base unit. |
| units_sold | Nonnegative integer up to 9,007,199,254,740,991; blank for unknown, allowed blank for partial. Complete requires an integer. |
| source_kind | customer_sales_report, customer_sales_events, or unknown. |
| source_reference | Optional non-sensitive source report/event batch reference, up to 256 characters. |
| coverage_status | complete, partial, or unknown. |
| attested | Literal lowercase true or false. true requires complete coverage and a known customer-sales source. |

CSV limits are 256 KiB of UTF-8 content and 500 data rows, filename up to 128 characters, JSON transport up to 1 MiB, and 32 KiB for manual/correction JSON. Header and field structure are strict. Embedded CSV quoting is handled by Python's standard csv reader. Product/day duplicates invalidate every duplicate row. Preview summarizes matching products, date span, valid/new/identical/conflicting/invalid rows, explicit zeros and declared attestations. A parseable quantity on an invalid row is only a submitted value; it never contributes to readiness.

Preview is validation only. Commit requires explicit confirmation, an unchanged file, matching preview digest (including current database revisions and product identities), and a workspace-scoped UUID idempotency key. Product rows are locked in stable ID order; the server repeats validation in the transaction. All new observations and the batch are committed together, or none are. Identical current observations create no additional sales revision; conflicts require the separate corrections operation. An identical request with its original key returns the original saved batch; different content or preview using that key returns 409. A fresh preview of already identical records can be accepted as a zero-new-row batch. No raw CSV content is returned by the API; accepted file content, checksum and batch provenance are stored in private PostgreSQL. The source reference is limited to non-sensitive identifiers. Retention/export and independent source verification are deferred.

### Private API

All paths below are under `/api/v1` and use the existing Supabase authorization and workspace resolution. The browser uses the explicitly allowlisted `/api/inventory/…` proxy, trusted write Origin, confirmed session, response shape guards and private, no-store responses. The API uses Pydantic strict input contracts and parameterized SQLAlchemy queries. POST input rejects unknown fields. List queries use bounded page and page_size (maximum 100).

| Operation | Contract |
|---|---|
| GET /sales | Effective observations; optional product_id, from_date, to_date, q (literal product name/SKU search), page, page_size. Dates inclusive; newest date first. |
| POST /sales | product_id, business_date, base_unit, units_sold (integer/null), coverage_status, source_kind, optional source_reference, attested (boolean), idempotency_key (UUID). Returns 201 with saved revision. |
| POST /sales/imports/preview | filename, csv_text. Returns 200 with rows, counts, content_sha256, preview_digest, can_commit. |
| POST /sales/imports/commit | Same filename and csv_text, preview_digest, idempotency_key, confirmed=true. Returns 201 with batch ID, filename, SHA-256, submitted/created/identical counts and timestamp. |
| GET /sales/imports/{import_id} | Private batch metadata. |
| GET /sales/{product_id}/{business_date}/revisions | Paginated descending revisions and source metadata. |
| POST /sales/{product_id}/{business_date}/corrections | Same sales values excluding product_id/business_date, plus expected_revision, correction_reason (required, max 1,000 characters), idempotency_key. Returns 201 with appended revision. |
| GET /forecasts/readiness | Existing policy and new provenance breakdown. |

Missing/foreign resources return 404, absent or invalid JWT 401, write-origin mismatch 403 at the browser proxy, changed preview/stale revision/duplicate observation/key conflict 409, malformed fields or CSV 422, oversize 413, wrong media type 415. Invalid individual rows appear in the successful preview with a safe issue message. Unexpected failures use existing redacted error handling. Manual writes with the same UUID and canonical payload replay the original revision. A duplicate day with a different key requires an explicit correction, even if its submitted values match. Correction locks the product, checks expected revision and appends the next revision with its reason and predecessor. History exposes source, actor, timestamps and batch links, with quantities from each revision.

### Additive migration and handoff

Revision `0006_sales_ingestion` extends daily_sales_observations with nullable ingestion method, recording actor, supplied source reference, attestation method and composite import batch/row link. The new sales_imports table has workspace/owner foreign keys, immutable accepted CSV and metadata, bounded content/count checks and a workspace-unique replay key. Existing rows retain all original fields and legacy provenance. Downgrade to 0005 is permitted when no Phase 8.2 history exists; imported or manual history blocks downgrade. The 0005 nonempty-sales downgrade guard remains in effect. No data backfill is performed.

Phase 8.3 can consume the effective ordered 28-date history after applying readiness and an explicit authorization and provenance policy. Model artifact licensing, customer-specific validation, point-in-time information availability, deterministic prediction contracts and production inference are separate decisions. The private M5 research bundle and sealed evaluation holdout remain separate. No model is deployed and no customer forecast is generated in this phase.

### Reproduce and verify

From the repository root, start an isolated temporary PostgreSQL container and build the test image.

```bash
docker build --target test -t stockpilot-phase82-test ./backend
docker run --rm -d --name stockpilot-82-postgres-test --network none \
  --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_DB=stockpilot_test -e POSTGRES_USER=stockpilot_test \
  -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine
docker exec stockpilot-82-postgres-test pg_isready -h 127.0.0.1 -U stockpilot_test -d stockpilot_test

docker run --rm --network container:stockpilot-82-postgres-test \
  -e INVENTORY_TEST_DATABASE_URL=postgresql+psycopg://stockpilot_test@127.0.0.1/stockpilot_test \
  stockpilot-phase82-test python -m pytest -q
```

Wait for disposable database readiness before executing pytest. Repeat the bounded synthetic benchmark inside the same isolated PostgreSQL network:

```bash
docker run --rm --network container:stockpilot-82-postgres-test \
  -e INVENTORY_TEST_DATABASE_URL=postgresql+psycopg://stockpilot_test@127.0.0.1/stockpilot_test \
  stockpilot-phase82-test python -m pytest -s -q tests/test_sales_ingestion.py -k maximum_import
docker stop stockpilot-82-postgres-test
```

Follow the [isolated browser stack instructions](../README.md#test-the-inventory-workspace-end-to-end), then run `npx playwright test --config tests/inventory/playwright.config.ts --browser chromium` from frontend. Use `sales.spec.ts` to target the new workflow, and `--browser webkit` for WebKit. Run `npm run lint`, `npm run typecheck`, and `npm run build` from frontend.

The backend suite passed **99 tests** (nine new ingestion and migration tests). The production frontend suite passed **45 tests**, the local-provider authentication/component suite passed **54 Chromium tests**, the isolated full inventory suite passed **16 Chromium tests**, and both new sales tests and three dashboard navigation regressions passed in WebKit. The first sales browser run exposed an ambiguous test locator (the product column-visibility checkbox shared the product selector label); scoping the locator to the filter region resolved it. ESLint, strict TypeScript and production build passed, with the existing TanStack React Compiler warning. No new dependencies or ML changes were needed.

The 500-row synthetic benchmark on disposable PostgreSQL 17 (57,683 CSV bytes) measured 40.574 ms preview, 121.233 ms commit, 5.785 ms readiness and 127.90 MiB peak process RSS (including pytest, API runtime and dependencies; excludes PostgreSQL server memory). This measures a local bounded fixture, and production-scale throughput remains unbenchmarked. Exact replay and concurrent collision/rollback behavior were verified in isolated tests.

### Normal local acceptance

After isolated PostgreSQL and Chromium integration passed, the normal local API alone was rebuilt. Compose API and PostgreSQL report healthy, Alembic is at `0006_sales_ingestion (head)`, and `alembic check` reports no new upgrade operations. All 12 pre-existing business table counts and aggregate row fingerprints matched before and after migration. Both daily_sales_observations and sales_imports remain empty. Public health/readiness returned 200. The OpenAPI document marks every sales/readiness operation as secured; unauthenticated list, preview and readiness requests returned 401 with private, no-store caching.

Live Supabase account acceptance remains pending. In the normal signed-in browser at `http://localhost:3000/dashboard/sales`, select an existing product and confirm genuine empty/readiness results. When authorized actual customer-sales reports exist, record a completed UTC date and verify it persists after refresh, including source and actor. Use the empty CSV template for further genuine observations, preview before explicit confirmation, check counts/readiness and review revisions. Use an explicit correction only when there is a genuine correction reason; history is immutable. Never use synthetic verification rows in a real workspace. Sign out and confirm the protected page redirects to login. The automated workflow uses synthetic fixtures and a local ES256 identity provider, so it cannot certify real hosted-account actions or external sales-source validity.

## Phase 8.3 — On-demand customer MA(28)

`GET /api/v1/forecasts?product_id=<internal-product-uuid>&forecast_origin=YYYY-MM-DD` returns a single product forecast. The optional origin defaults to yesterday UTC. The browser equivalent is `/api/inventory/forecasts` with the same query parameters. The server forwards the confirmed session's bearer token. FastAPI requires a verified ES256 Supabase identity, resolves the product through its owner's workspace and uses private, no-store caching on success and failure.

Let S be the integer sum of the eligible observations from origin minus 27 days through origin, inclusive. Every target from origin plus 1 through origin plus 28 has expected units S / 28. The horizon total is exactly S. Observed zero days contribute zero, including an entire verified zero-sales window. A missing day has no inferred quantity. The estimator describes future customer sales under a constant recent-average assumption. Commercial forecast accuracy, lost sales, uncertainty intervals and stock availability cannot be established by this calculation.

### Response

Both outcomes return HTTP 200 with the existing readiness fields (product, origin, UTC, horizon, required days, status, eligibility counts by provenance, eligible coverage boundaries, reasons and next action). Additional fields are:

| Field | Meaning |
|---|---|
| generated_at | UTC response generation timestamp. Only effective input history determines prediction values. |
| historical_observation_count | Number of distinct observed dates in the required window, including ineligible observations. |
| source_day_counts | Date counts grouped by declared source kind for the effective observations present. Omitted kinds have no observations. |
| forecast | Null for insufficient data. Otherwise contains model_name MA(28), model_version 1 (string), historical_units_sold, average_daily_units, total_predicted_units, predictions and limitation. |
| predictions | Exactly 28 ordered entries with target_date, horizon_step (1–28), predicted_units and product base_unit. |

Daily estimates are finite nonnegative JSON numbers. The engine sums Python integers before one binary64 division. The serializer emits a round-trippable daily value. Historical and predicted totals are exact decimal integer **strings** because summing 28 valid quantities can exceed JavaScript's safe-integer range. Consumers should use these totals directly. Generation time can differ between identical requests.

One PostgreSQL SELECT obtains ownership, product unit and the latest revision per date within the bounded window from the same statement snapshot. An outer join retains an owned product with no observations. Both eligibility and MA(28) use the materialized rows once. Each request sees an atomic import or correction as committed at the snapshot. A later request sees later commits. Queries with historical origins use current corrected history through that business date; they do not simulate the data available to an analyst on the historical date. The query excludes all later business dates. Inference has no write path, model runtime or persistence dependency.

The existing eligibility reasons and next actions apply, including sales_history_unavailable, missing_dates, incomplete_coverage, unverified_provenance, unit_mismatch and invalid_observation. Invalid authentication returns 401; absent/foreign products share a 404; invalid parameters, workspace overrides and incomplete/future origins return 422. Database failures return a sanitized private 500. The browser client retains the existing session-expiration redirect and reports service/transport errors independently of insufficient history.

### Verification and reproduction

From the repository root, use an empty temporary PostgreSQL database:

```bash
docker build --target test -t stockpilot-phase83-test ./backend
docker run --rm -d --name stockpilot-83-postgres-test --network none \
  --tmpfs /var/lib/postgresql/data -e POSTGRES_DB=stockpilot_test \
  -e POSTGRES_USER=stockpilot_test -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine
until docker exec stockpilot-83-postgres-test pg_isready -h 127.0.0.1 -U stockpilot_test; do sleep 1; done
docker run --rm --network container:stockpilot-83-postgres-test \
  -e INVENTORY_TEST_DATABASE_URL=postgresql+psycopg://stockpilot_test@127.0.0.1/stockpilot_test \
  stockpilot-phase83-test python -m pytest -q
docker run --rm --network container:stockpilot-83-postgres-test \
  -e INVENTORY_TEST_DATABASE_URL=postgresql+psycopg://stockpilot_test@127.0.0.1/stockpilot_test \
  stockpilot-phase83-test python -m pytest -q -s tests/test_ma28.py -k benchmark
docker stop stockpilot-83-postgres-test
```

Follow the [disposable browser stack setup](../README.md#test-the-inventory-workspace-end-to-end), including its fixture environment exports. From frontend run:

```bash
npm run lint
npm run typecheck
npm run build
npm run test:e2e
npx playwright test --config tests/inventory/playwright.config.ts --browser chromium
npx playwright test --config tests/inventory/playwright.config.ts --browser webkit sales.spec.ts
```

In 20 local synthetic requests to one eligible product, the median database cursor execution took 0.617 ms and the median full TestClient HTTP request took 3.760 ms. The measured large-quantity response was 3,779 bytes. Linux peak process RSS was 114.39 MiB including pytest, API and client, excluding PostgreSQL. Each inference executed one read statement. The endpoint supports one product per request. Local timings do not measure production-scale concurrency or external JWKS/network latency.

### Phase 8.4 handoff

Keep MA(28) as a reproducible benchmark. A LightGBM candidate requires authorized commercial training/serving rights, customer-domain chronological evaluation, point-in-time features and identity mapping, reproducible artifact/version checks, and an explicit fallback and monitoring policy before any serving decision. The existing M5 research challenger remains isolated.

### Phase 8.3 acceptance

The isolated PostgreSQL suite passed 104 tests, including five new forecast tests. They exercise fractional and all-zero windows, large exact totals, ordered dates across New Year, horizon leakage, effective corrections, atomic imports during reads, tenant denial, invalid JWTs, private errors and read-only inference. The existing readiness tests exercise UTC midnight and invalid stored quantity classification. Chromium passed 17 inventory-stack, 54 local-provider authentication and component, and 45 production frontend tests. Strict TypeScript and the production build passed. ESLint reported only the existing TanStack React Compiler warning. WebKit passed three focused sales/forecast tests, including same-origin forecast success, insufficient history, malformed queries, expired sessions and transport failure.

Normal local health and readiness returned 200. OpenAPI lists the secured GET, and an unauthenticated request returned 401 with private, no-store caching. Alembic remains at 0006_sales_ingestion with no new upgrade operations. Read-only counts before and after the API rebuild showed one product and zero observations. A direct call to the forecast service under a read-only PostgreSQL transaction for the existing product returned `insufficient_data`, `sales_history_unavailable`, 28 missing days and a null forecast. Hosted Supabase owner acceptance remains pending. To check without writing data, sign in normally, select an existing product in Sales History, copy its product UUID, then open the same site's `/api/inventory/forecasts?product_id=<uuid>`. With the current empty history, expect HTTP 200, insufficient_data, missing_days 28, sales_history_unavailable and forecast null.

## Phase 8.4 — Controlled challenger

`GET /api/v1/forecasts` and the same-origin `GET /api/inventory/forecasts` accept the existing product and origin plus at most one optional `strategy`. The readiness endpoint is unchanged.

| Strategy | Authorized response (HTTP 200) |
|---|---|
| omitted or `ma28` | Existing flat Phase 8.3 response. The engine is `moving_average_28` version `1`. Eligible forecasts retain the wire name `MA(28)`. Insufficient history still produces `insufficient_data` and a null forecast. |
| `lightgbm` | `status=unavailable`, `requested_strategy=lightgbm`, `model_id=lightgbm_direct_final`, `model_version=m5-trial13-development-v1`, null `strategy_used` and null `forecast`. The nested `readiness` contains the normal sales readiness result, including its own status, reasons and next action. |

The rejection codes are `research_only`, `customer_identity_incompatible` and `customer_validation_pending`. They describe deployment restrictions, even for ready products. The caller can request MA(28) separately. No automatic substitution occurs. Missing files, a broken runtime or a research opt-in cannot alter either customer response. The offline Phase 7 helper can label a baseline fallback. The new research adapter rejects that result and discards every fallback row.

Authentication and owner scoping precede product-specific responses. Missing credentials return 401, absent or foreign products return 404 and unknown or repeated strategies, workspace overrides and model paths return 422. Private, no-store applies to errors too. The proxy checks the shape for the requested strategy before forwarding a successful response. The customer API never accepts research identities, features, files or future covariates.

### Isolated acceptance and request cost

Use the [PostgreSQL reproduction commands](#verification-and-reproduction) above with the current checkout and a fresh image/container tag (replace `83` with `84` in the names). Use the linked disposable browser stack with the same frontend checks, selecting `sales.spec.ts` for both Chromium and WebKit. See [research reproduction](DATA_SCIENCE.md#phase-84--challenger-compatibility).

- PostgreSQL passed 106 backend tests. Chromium and WebKit each passed three sales and forecast integration tests. Frontend production and local-provider suites passed 45 and 54 tests respectively. Strict TypeScript and production build passed. ESLint had one existing TanStack React Compiler warning and no errors.
- Three alternating pairs of the previous and current Docker test images each ran 20 eligible requests per image against the same disposable PostgreSQL service. Median of run medians for TestClient was 2.540 → 2.646 ms (+0.106 ms). Ranges were 2.477–2.655 and 2.540–2.738 ms. SQL medians were 0.384 → 0.398 ms. Both used one statement and returned 3,779 bytes in the large-quantity case. Current peak test-process RSS was 114.90–114.98 MiB. A separate run during concurrent build work measured 5.881 ms. Local variation and overlapping ranges limit conclusions about regression. These checks exclude hosted authentication and production load.
- Local Compose readiness returned 200 after the API-only refresh. OpenAPI showed bearer protection and the default strategy. An anonymous challenger request returned 401 with private, no-store. Alembic reported `0006_sales_ingestion` at head with no drift. Hosted owner acceptance remains pending. Use the existing read-only owner check above and append `&strategy=lightgbm` to check unavailability and nested readiness without entering sales.

### Phase 8.5 handoff

Use `sales.forecast(productId, origin, signal)` by default. Keep the base unit, UTC origin, exact totals and model version visible. Separate insufficient history, transport/authentication errors and model availability. If a challenger availability check is needed, `sales.challenger` only returns a validated rejection. Use its nested readiness for sales actions. Leave customer LightGBM disabled and never chart nulls as zeros or present recorded sales forecasts as unconstrained demand. No dashboard work is included here.

## Phase 8.5 — Demand Forecasting dashboard

Sign in and open `/dashboard/forecasts` through the sidebar or command palette. Search for an active product by name or SKU, then choose it. The selector requests up to 100 matching products from the authenticated catalog. Narrow the search for larger catalogs. Selection survives search and date changes within the page. Reloading clears the selection. URL parameters never select products or control workspace identity. Archived products remain available for review in Sales History.

The origin is the last historical date, initially yesterday UTC. The date control rejects incomplete days and dates before 0001-01-28. Dates on the chart and in the tables use UTC. Changing the product or date immediately removes the preceding report. Refresh reloads both reads. Loading, retry, sign-in redirection and empty catalog guidance use the existing private inventory client.

### Data and interpretation

1. The browser sends one private GET to `/api/inventory/forecasts` for the chosen product and origin, with no model override. Only a validated MA(28) v1 response can populate the chart. An unavailable model or malformed response cannot become an empty history or a numeric forecast.
2. For insufficient history, show the verified numerator, required days, missing and ineligible counts, reason messages and a link to record or import real observations. Explicitly verified zeros count, including 28 zero days.
3. Since Phase 8.6, the dashboard requests `include_history=true`. The server returns the effective history from the same SELECT as the forecast. See [snapshot details](#phase-86--final-integration-audit).
4. Solid circles show observations. A vertical separator marks the first forecast day. A separate dashed line with diamonds shows the 28 constant expectations. No interpolation across the cutoff, simulated variability or intervals. The table, chart and totals use the API result directly. Long daily averages use an explicit approximation mark on the summary card. The accessible tables preserve the full returned numeric representation. The exact historical and expected totals are formatted from decimal strings with BigInt.
5. Source kind, attestation counts, model version, generation time, history coverage and forecast dates accompany the estimate. Sales can be constrained by availability. The chart makes no claim about stockouts, lost sales or accuracy.

### Dashboard verification

Use the [disposable test stack](../README.md#test-the-inventory-workspace-end-to-end) with its two fixture environment exports, then run these commands serially from frontend. Use an absolute path for screenshots. The tests create synthetic records only in the isolated stack.

```bash
npm run lint
npx tsc --noEmit
npm run build
npm run test:e2e
export INVENTORY_E2E_CAPTURE_DIR="$(mktemp -d)"
npx playwright test --config tests/inventory/playwright.config.ts --browser chromium
npx playwright test --config tests/inventory/playwright.config.ts --browser webkit forecasts.spec.ts sales.spec.ts
```

For the backend use the [disposable PostgreSQL commands](#verification-and-reproduction). The unchanged Python test image passed 106 tests. Chromium passed 20 inventory-stack cases. WebKit passed six sales and forecast cases. Checks covered owner isolation, anonymous denial, unsupported strategy, network retry, expired sessions, stale requests, zero sales, a missing day, exact rows and base units, keyboard controls, dark/light themes and page width at 320, 390, 768, 1024 and 1440 pixels. The CSS and chart support reduced motion. Manual screen-reader and hosted owner acceptance remain outstanding.

In one local development run per engine, navigation through enabled product selector took 644 ms in Chromium and 1,021 ms in WebKit. Selection through forecast response took 36 and 28 ms respectively. Plot mount through first SVG path took 56 and 113 ms, including deferred chart initialization. Each selection issued one forecast request. These are single local observations with a test provider, excluding external network latency. The production route's five page entry JS chunks total 57.99 KiB individually gzipped, excluding layout/runtime and dynamic imports. The Sales History page entry changed from 74.12 to 74.57 KiB. No chart library was added.

For read-only hosted acceptance choose an existing product with no sales and verify 0 of 28 eligible days, missing 28 and no predictions. Do not add sample sales. The research challenger remains disabled.

## Phase 8.6 — Final integration audit

### Correction consistency and compatibility

Phase 8.5 fetched forecast and effective observations separately. A PostgreSQL regression committed a correction on another connection between forecast SELECT and response construction. A second history read saw revision two while the forecast still represented revision one. The earlier timestamp and total checks could reject a legitimate concurrent update. Neither check can give two HTTP calls the same database snapshot.

Use `GET /api/v1/forecasts?product_id=<uuid>&forecast_origin=YYYY-MM-DD&include_history=true` or the same query on `/api/inventory/forecasts`. FastAPI projects only business date, units sold and revision from the existing materialized rows. Product authorization, unit, latest revision per date, provenance counts, coverage, MA(28) inputs and returned history share one READ COMMITTED statement snapshot. No additional history query runs. The dashboard and proxy validate ordered dates, revisions, quantities and exact sum. The dashboard checks product, origin and unit before rendering. Insufficient data has an empty history and null forecast. Disabled LightGBM never returns observations. Duplicate forecast arguments are rejected. Omission of the new flag preserves the Phase 8.3 wire shape.

The pending response kept the original historical value and its corresponding forecast. Refresh then showed the corrected value and new mean together. This guarantee covers a single forecast response. An open tab can still become outdated. Use Refresh after external edits. The catalog selector loads separately. A historical origin uses today's effective corrections through that date.

### Verification and controls

- Isolated PostgreSQL and signed local-provider browsers exercised repeated CSV ingestion of 27 days, no duplicate observations, manual day 28, owner attestation, independent arithmetic, a correction during a delayed response, refresh and rapid origin changes. Verified zeros produce zero predictions. Missing or incomplete observations suppress the projection. Leap day, month and year boundaries, extremes and later sales exclusions are covered.
- The same-origin proxy confirms the session and subject, checks write origins and forwards the bearer privately. FastAPI validates the configured issuer, audience, expiry, UUID subject, signing key and algorithm. Forecast generation requires ES256. Sales and readiness retain the shared ES256/RS256 verifier. The server derives workspace ownership. Foreign products return 404. Responses and handled errors remain private, no-store.
- CSV accepts the strict eight-column template, at most 500 rows and 256 KiB of UTF-8 CSV within a bounded JSON envelope. Commit requires explicit confirmation, checks the workspace/content/row digest after locking products and uses a scoped idempotency key. The digest detects changed previews. Authorization comes from the authenticated workspace. Tests cover mismatched previews, stale corrections, malformed and duplicate inputs, overlapping imports, replay and rollback. Attestation is an owner assertion. Stock movements are separate.
- Before and after the API-only rebuild, Alembic reported head 0006_sales_ingestion with no drift. Read-only counts and aggregate row fingerprints matched for workspaces, products, balances, movements, suppliers, orders, sales revisions and import batches. No live data writes, database reset or migration were required. Normal readiness returned 200 and an anonymous snapshot request returned 401 with private, no-store.

### Local measurements

Twenty requests per operation on the same synthetic large-quantity case, median SQL cursor execution and TestClient request duration, one statement per request:

| Operation | SQL ms | HTTP ms | Body bytes |
|---|---:|---:|---:|
| Readiness | 0.366 | 2.554 | 449 |
| Original forecast contract | 0.376 | 2.624 | 3,779 |
| Forecast with effective history | 0.366 | 2.630 | 5,863 |

Phase 8.3 recorded 3.760 ms and Phase 8.4 recorded 2.646 ms on the original response. The combined result adds 2,084 bytes in this case and eliminates the separate sales-page request. A 500-row, 57,683-byte import measured 17.63 ms preview, 74.60 ms commit and 3.94 ms subsequent readiness. Full-suite process high-water marks were 145.49 MiB by the snapshot benchmark and 172.49 MiB by the import benchmark, including pytest and TestClient, excluding PostgreSQL. A separate focused run peaked at 121.14 MiB by the snapshot check. RSS cannot isolate the incremental cost of an individual request.

Local development browser timings in milliseconds, one sample per browser:

| Browser | Selector ready | Forecast response | First chart SVG path |
|---|---:|---:|---:|
| Chromium | 681 | 28 | 64.8 |
| WebKit | 768 | 29 | 92 |

Phase 8.5 recorded 644/36/56 and 1,021/28/113 respectively. No latency improvement is inferred from single samples. One forecast request per selection or refresh and zero separate sales requests were observed. Production page entry JS measured 57.99 KiB forecasts and 74.76 KiB Sales History versus 57.99 and 74.57 KiB in Phase 8.5, individually gzipped from entryJSFiles excluding dynamic imports and shared layout. No new dependencies.

### Reproduction and hosted acceptance

Follow [dashboard verification](#dashboard-verification) and the isolated PostgreSQL commands above. Build the test image from the current backend and run `python -m pytest -q -s` in that disposable container to include timings. Use the [focused ML contract command](DATA_SCIENCE.md#phase-84--challenger-compatibility) only with authorized development artifacts. No training or holdout access is required.

No authorized hosted owner browser session was available. Sign in normally, check the existing product in Inventory and Sales History, open Demand Forecasting, select that product and yesterday UTC, and confirm zero eligible dates, 28 missing and no prediction for the current empty workspace. Refresh, then verify an expired or signed-out session redirects to login and a fresh sign-in restores the same product. Keep tokens and headers private. Create no sales for this check.

### Final isolated results

Passed 108 PostgreSQL tests, 45 production frontend tests, 54 local-provider authentication and component tests, 21 Chromium inventory integration tests, seven WebKit forecast and sales tests and 45 focused ML contract tests. Total 280 with no failures or skips in these suites. Repeat runs of the four forecast cases per browser including tooltip precision and keyboard table scrolling also passed. ESLint reported only the existing TanStack compiler warning. Strict TypeScript, production build and diff checks passed. Browser logs included color-setting warnings, reduced-motion notices and expected authentication errors from negative tests. A scoped scan of 52 production JavaScript files and local logs found no matches for checked credential patterns or selected local secret values. This check cannot establish absence of all possible leaks.

Both engines checked 320, 390, 768, 1024 and 1440px in dark and light modes with reduced motion. Reviewed fixture screenshots in test-results/phase86. The separate flat series, cutoff and history remained readable. Narrow screens retain a scrolling table and the native product selector can shorten its selected label. Keyboard legend toggling, chart table disclosure, labeled scroll region, field errors and accessible table contents were exercised. Manual assistive-technology testing and hosted owner checks remain pending. Phase 8 is closed for implementation and isolated verification only.

### Phase 9 handoff

Available inputs are workspace/product UUIDs, base unit, optional recorded on-hand balance, movement ledger, effective daily customer sales, MA(28) expected sales, supplier-product links with optional lead time and minimum order quantity, and order lines with ordered, received and cancelled quantities. Submitted orders and partial receipts may provide outstanding supply. Drafts, cancellations and completed receipts need separate handling. Expected delivery dates can be absent.

Resolve unknown balances, reservations, supplier choice, lead-time variability, delivery reliability, order multiples, units, service levels, safety stock, stock availability and lost-sales evidence before enabling decisions. A flat 28-day sales estimate supplies neither a demand distribution nor an approved rule for longer lead times. Validate policy, time alignment and error costs before deriving reorder advice or stockout probabilities. No Phase 9 calculations are implemented.

## Phase 9.1 planning boundary

[Replenishment readiness](REPLENISHMENT.md) reuses the completed UTC origin and MA(28) eligibility rules in the same transaction as stock and supply reads. It generates no predictions. A forecast-ready product still needs approved policy and availability semantics. Explicit zero sales remain valid observations and do not establish a stockout.

## Phase 9.2 lead-time boundary

The policy cannot move MA(28)'s origin beyond yesterday UTC. Today is the first forecast day and the hypothetical order placement date. A valid calendar-day estimate adds elapsed days to today, including weekends. Existing purchase dates are independent. An unavailable business calendar blocks planning. The service checks historical eligibility without inference. A ready input set does not guarantee that 28 forecast days cover lead time plus review. Phase 9.3 must explicitly check the horizon and define which delivery-day observations count. No extrapolation, supplier uncertainty, service-level estimate or reservation measurement is implied. See [planning inputs](REPLENISHMENT.md).

## Phase 9.3 projection for replenishment

The forecast endpoint and planning service share `project_ma28` and the existing operational engine. The planning call uses the already verified, effective rows from the stock and purchasing snapshot. It checks the MA(28) identity, yesterday's UTC origin, consecutive target dates and consistency with the constant daily mean. Exact arithmetic retains the forecast window's integer total over 28, avoiding rounding the public float before supplier constraints. Today is a full expected sales day. No custom origin, challenger, future actuals or extrapolation is accepted. See [the periodic-review contract](REPLENISHMENT.md#phase-93-periodic-review).

## Phase 9.4 deterministic exposure

The projection requires all 28 consecutive MA(28) future dates even when the policy protection window is shorter. With yesterday as UTC origin, the first day is today and the last is today + 27. The same approved model and exact fractional daily expectation feed the baseline and all alternatives. A bounded demand change scales that expectation without modifying any observation, estimating unconstrained demand or retraining. Unobserved sales cannot be filled with zeros. [Cumulative coverage](REPLENISHMENT.md#daily-convention-and-interpretation) is conditional after a deficit. It is neither a physical stock trajectory nor a statistical stockout probability.

## Phase 9.5 coverage interpretation

Replenishment Intelligence displays the existing operational MA(28) estimate in product base units, with the UTC origin and approved planning assumptions. Scenario percentages scale that estimate inside the simulation only. No alternative trains a model, changes sales observations or exposes a research challenger. The forecast represents recorded sales under existing constraints. The projected balance after a deficit remains conditional because lost sales and backorders are unresolved. The chart and daily table use the same [28-date response](REPLENISHMENT.md#phase-95-replenishment-intelligence) and never extend the forecast to accommodate a late receipt.
