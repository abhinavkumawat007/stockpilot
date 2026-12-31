# Inventory catalog and stock movement API

Phase 5.2 exposes the catalog under `/api/v1`. Phase 5.3 uses these endpoints from the protected Inventory workspace through a same-origin Next.js proxy.

## Authentication and workspace scope

Send `Authorization: Bearer <Supabase access token>`. The existing verifier checks the signature, expiry, configured issuer and audience, and returns the UUID subject. Workspace resolution derives ownership from that verified subject. The API accepts no workspace or owner override. The first authenticated catalog request can create the caller's workspace, including a call to `GET /workspace`. Subsequent requests reuse it.

Concurrent provisioning uses the unique owner constraint and PostgreSQL's `INSERT … ON CONFLICT DO NOTHING`. If another transaction inserts first, a second statement at the default Read Committed isolation level reads the committed workspace. Category and product lookups always use the resolved workspace. A foreign ID and a nonexistent ID yield the same response, including when assigning a category to a product. [PostgreSQL Read Committed isolation](https://www.postgresql.org/docs/17/transaction-iso.html#XACT-READ-COMMITTED)

Private inventory, purchasing and dashboard responses carry `Cache-Control: private, no-store`, including validation, authorization, conflict and server-error responses. The public health and readiness routes retain their existing contracts. Configure the API with the intended Supabase project and keep bearer tokens out of URLs and logs. The CORS origin allowlist applies to browser requests. FastAPI authorizes direct requests with the verified bearer token. The cookie-authenticated Next.js proxy additionally checks the exact trusted origin on writes, restricts methods and paths, and limits JSON bodies to 32 KiB.

## Endpoints

| Method | Path | Success | Behavior |
| --- | --- | --- | --- |
| GET | `/workspace` | 200 | Resolve or provision the caller's workspace. Returns `id` and `created_at`. |
| GET | `/categories` | 200 | List categories with search and pagination. |
| POST | `/categories` | 201 | Create a category. |
| GET | `/categories/{category_id}` | 200 | Retrieve a category. |
| PATCH | `/categories/{category_id}` | 200 | Update supplied category fields. |
| DELETE | `/categories/{category_id}` | 204 | Remove an unused category. A product reference, including an archived one, prevents deletion. |
| GET | `/products` | 200 | List products with search, filtering, sorting and pagination. |
| POST | `/products` | 201 | Create an active product with unknown on-hand stock. |
| GET | `/products/{product_id}` | 200 | Retrieve an active or archived product. |
| PATCH | `/products/{product_id}` | 200 | Update supplied catalog fields. |
| DELETE | `/products/{product_id}` | 200 | Remove a product after exact SKU and deletion scope confirmation. |
| POST | `/products/{product_id}/archive` | 200 | Set `is_active` to false and retain inventory history. |
| POST | `/products/{product_id}/restore` | 200 | Set `is_active` to true. |

Archive and restore return the product and are idempotent. SKU uniqueness includes archived products, so an archived SKU remains reserved.

### Irreversible product removal

The authenticated owner sends `DELETE /api/v1/products/{product_id}` through `/api/inventory/products/{product_id}` with a trusted origin and JSON body `{"sku":"P-001","scope":"product_and_records"}`. Forward DELETE bodies unchanged. The explicit scope prevents an older dialog from authorizing removal of history. Invalid or missing fields and workspace overrides fail validation (422). Missing or invalid authentication returns 401, untrusted proxy origins 403, and unknown, deleted or foreign products 404. A stale SKU or unexpected foreign-key restriction returns 409 without partial changes.

Both outcomes return 200 with `outcome` and `ledger_retained`. Both remove the balance, supplier links and standalone stock history. For `permanent`, the product is erased and the SKU is released. For `logical`, a final [deletion marker](INVENTORY_DATABASE.md#authorization-indexing-and-deletion) protects sales, policy or purchasing history. The SKU and category remain referenced. A true `ledger_retained` indicates a preserved receipt-linked stock ledger. Deleted products cannot be restored, ordered or received. Resolve pending deliveries first. Existing orders are never automatically changed. Use Archive instead for reversible removal. Refresh the catalog after an interrupted response.

## Request and response fields

Category creation requires `name` and accepts an optional `description`. A category response includes `id`, `name`, `description`, `created_at` and `updated_at`.

Product creation requires `category_id`, `sku`, `name` and `base_unit`. Optional fields are `description`, `unit_cost`, `currency` and `reorder_threshold`.

- Category names are limited to 120 characters, SKUs to 80, product names to 160 and base units to 32. Required text cannot be blank. Leading and trailing ASCII spaces are trimmed. Category names and SKUs compare case-insensitively within a workspace using the database collation. Descriptions can be up to 4,000 characters.
- Send `unit_cost` as a nonnegative fixed-point JSON **string** with at most 14 integer digits and four fractional digits. Send a three-letter uppercase currency code alongside the amount. Omit both fields or send both as `null` to represent an unknown cost. Cost responses are decimal strings at the database scale. JSON numbers are rejected for cost input.
- A known reorder threshold is a nonnegative integer in base units, at most 9,007,199,254,740,991. A null threshold stays unknown.
- Omit unchanged fields in a PATCH. Explicit null clears nullable fields. A saved cost must have a currency after merging the patch. Null cannot clear required fields. An empty patch is invalid.
- Product responses return `id`, `category_id`, `category_name`, all catalog fields above, `is_active`, `on_hand`, `created_at` and `updated_at`. Timestamps use UTC ISO 8601 strings ending in `Z`.
- `on_hand` is read-only. A missing balance returns `null`. A recorded zero returns `0`. Creating or editing a product never initializes or changes a stock balance. Once a balance or movement exists, changing the base unit would reinterpret stored quantities and returns 409.

Browse the OpenAPI schema at `/docs` or `/openapi.json`.

## Lists

Both list routes accept `q`, `page` and `page_size`. Search is a case-insensitive literal substring of category name or product name and SKU. Percent and underscore are treated as literal characters. Page numbers start at 1, with a maximum of 2,147,483,647. Page size defaults to 25 and allows 1–100 items.

Products accept `category_id`, `status=active|archived|all` (default `active`), `sort_by=name|sku|created_at|updated_at` (default `name`), and `sort_direction=asc|desc` (default `asc`). A foreign or missing category filter gives an empty result. Category names and product name/SKU sorts are case-insensitive. Every order uses ascending UUID as a tie-breaker. Offset pagination can shift between requests as the catalog changes.

Lists return `{ "items": [], "page": 1, "page_size": 25, "total": 0 }`. The `total` counts all records matching the filters regardless of page. Pages beyond the end return an empty array with the matching count.

## Errors

Responses use `{"detail": "…"}`. They omit submitted values, database errors and credentials. Unexpected endpoint failures are contained before the ASGI server can log their raw exception text. The application logs the exception class only, and the database engine hides bound parameters in its diagnostics.

| Code | Meaning |
| --- | --- |
| 401 | Missing, expired or invalid bearer token. Includes `WWW-Authenticate: Bearer`. |
| 404 | Product or category missing from the caller's workspace. |
| 409 | Duplicate name or SKU, category in use, restricted base-unit change, deletion dependency or SKU confirmation mismatch. |
| 422 | Invalid fields, IDs, query options or merged cost and currency. Validation returns `"Invalid request."`. |
| 500 | Unexpected catalog or database failure. Mutations roll back and the response is sanitized. |
| 503 | Supabase identity verification is unavailable. |

## Local examples

Use a local API configured for the intended Supabase project and an access token from an authorized test account. Set `STOCKPILOT_ACCESS_TOKEN` without printing it. The placeholders below represent local test values.

```bash
curl --fail-with-body -H "Authorization: Bearer ${STOCKPILOT_ACCESS_TOKEN}" \
  http://127.0.0.1:8000/api/v1/workspace

curl --fail-with-body -H "Authorization: Bearer ${STOCKPILOT_ACCESS_TOKEN}" \
  -H 'Content-Type: application/json' \
  --data '{"name":"Local test category"}' \
  http://127.0.0.1:8000/api/v1/categories

curl --fail-with-body -H "Authorization: Bearer ${STOCKPILOT_ACCESS_TOKEN}" \
  -H 'Content-Type: application/json' \
  --data '{"category_id":"<category UUID>","sku":"LOCAL-001","name":"Local test product","base_unit":"each","unit_cost":"12.3400","currency":"USD"}' \
  http://127.0.0.1:8000/api/v1/products

curl --fail-with-body -H "Authorization: Bearer ${STOCKPILOT_ACCESS_TOKEN}" \
  'http://127.0.0.1:8000/api/v1/products?status=active&sort_by=sku&page=1&page_size=25'
```

## Frontend and inventory handoff

The [catalog proxy](ARCHITECTURE.md#catalog-access-from-the-web) forwards the verified session access token through the shared API client. Inventory maps table search, sorting and pagination to the list parameters and uses `total` for server-side page counts. It distinguishes missing balances and thresholds from zero, preserves decimal costs as strings, and refreshes affected lists after writes. The proxy returns safe conflict and validation feedback.

## Stock movements

These paths are under `/api/v1` and use the same verified workspace identity.

| Method | Path | Success | Behavior |
| --- | --- | --- | --- |
| POST | `/products/{product_id}/opening-stock` | 201 | Establish stock from a physical count, including zero. |
| POST | `/products/{product_id}/movements` | 201 | Post a receipt, shipment or adjustment. |
| GET | `/movements` | 200 | List workspace history. |
| GET | `/movements/{movement_id}` | 200 | Read one movement and its product metadata. |
| GET | `/products/{product_id}/movements` | 200 | Read history for a specific active or archived product. |

Each POST requires an `idempotency_key` UUID. Opening stock also requires a nonnegative integer `quantity` and a `reason`. Ordinary movements require `movement_type` and signed integer `quantity_delta`. Use `received` for positive stock, `shipped` for negative stock or `adjusted` for either nonzero sign. An adjustment requires a reason. Opening and adjustment reasons must contain 8–1,000 characters after trimming. Receipts and shipments can include optional notes in the same `reason` field.

Quantities have a maximum magnitude of 9,007,199,254,740,991 whole base units. Use JSON integers. Both POSTs accept an optional `base_unit` precondition, a trimmed `transaction_reference` up to 120 characters and an optional ISO 8601 `occurred_at` with an explicit offset. The server records the posting time, uses it as the default occurrence time and rejects future occurrences. Workspace, actor and resulting stock come from the server. Extra request fields are rejected.

A successful POST returns the immutable movement ID, product ID, movement type, signed delta, `on_hand_after`, reference, reason, verified actor subject, occurrence time and creation time. Both timestamps are serialized in UTC. An identical request with the same key returns the original 201 and the saved result. Conflicting reuse, unknown balance for an ordinary movement, repeat initialization, archived products, insufficient stock and overflow return 409. A foreign ID has the same 404 response as a missing ID. Movement records can be corrected only by posting a compensating movement.

History lists use `page` and `page_size` and return `total` like the catalog lists. Filter with `product_id`, literal name or SKU substring `q`, `movement_type` (including `opened`), and optional timestamp bounds `from_at` (inclusive) and `before_at` (exclusive). Product history fixes the product scope to the path. Lists sort by descending occurrence time and descending movement UUID as the stable tie-breaker. History responses include current product name, SKU and base unit. Older rows can return null for actor and posted balance.

The Next.js proxy checks write origin and forwards the original JSON text so strict integer validation can reject fractional literals near the numeric limit. See the [stock ledger design](INVENTORY_DATABASE.md#ledger-and-reconciliation).

## Suppliers and purchase orders

All paths below use the `/api/v1` prefix and the same verified workspace identity as the catalog.

| Method | Path | Behavior |
| --- | --- | --- |
| GET, POST | `/suppliers` | List or create suppliers. Filter by active or archived status, search names, contact names and email, or sort by name or creation date. |
| GET, PATCH | `/suppliers/{supplier_id}` | Read or update supplier contact details. |
| POST | `/suppliers/{supplier_id}/archive`, `/restore` | Make a supplier unavailable or available for new purchasing. |
| GET | `/suppliers/{supplier_id}/products` | Page through associated product terms by product name, SKU or vendor reference. |
| PATCH, DELETE | `/suppliers/{supplier_id}/products/{product_id}` | Create or replace product terms, or remove the association. |
| GET, POST | `/purchase-orders` | List by reference, supplier name, status or supplier ID, or create a draft. |
| GET, PATCH | `/purchase-orders/{order_id}` | Read order and items, or replace the draft and its item list. |
| POST | `/purchase-orders/{order_id}/submit`, `/cancel` | Submit a draft or cancel outstanding units. |
| GET, POST | `/purchase-orders/{order_id}/receipts` | List historical receipts and their movement IDs, or post a delivery. |

Supplier creation requires `name` and accepts optional `contact_name`, `email`, `phone`, `address` and `notes`. Supplier terms accept an optional `supplier_reference`, optional `lead_time_days` from 0 to 3,650, `minimum_order_quantity` of at least one (default one), and paired `unit_cost` and `currency`. Lists use `q`, `page`, `page_size` and `total` as in the catalog.

Send an order draft with `supplier_id`, `reference`, `currency`, `order_date`, optional `expected_delivery_date` and `notes`, and 1–50 distinct product lines. Each line has `product_id`, `ordered_quantity` and `unit_cost`. Dates use YYYY-MM-DD. Prices are decimal strings of up to 14 integer and four fractional digits. Use whole positive JSON integer quantities within the stock limit. Order responses include ordered, received, cancelled and outstanding quantities per line, exact line and original order totals, and the recorded lifecycle timestamps.

Send receipt `items` with distinct `order_item_id` and `quantity` pairs, a UUID `idempotency_key`, and optional `reference` and `notes`. A receipt response includes the order ID, actor, time, resulting order status and the committed stock movement ID for each received line. Identical retries return the original 201 receipt. A different payload using the same key returns 409. Unknown balances, inactive receiving products, invalid transitions and deliveries beyond outstanding quantities also return 409. Foreign resource IDs return 404. Workspace and actor fields come from the server. [State transitions and locking](INVENTORY_DATABASE.md#supplier-and-purchasing-records)

Order detail reads return the header, exact total cost and all order lines from one statement snapshot. A concurrent receipt or draft edit cannot mix earlier header fields with later line quantities. A list still uses separate count and page statements, and pages can shift as authorized records change.

## Dashboard overview

`GET /api/v1/dashboard/overview` returns HTTP 200 and a `DashboardOverview` object for the workspace resolved from the verified JWT subject. The browser uses `GET /api/inventory/dashboard/overview` through the existing authenticated Next.js proxy. Both successful responses use `Cache-Control: private, no-store`. No caller-supplied workspace, date range or filter is supported. Missing or expired authentication returns 401.

| Field | Type and meaning |
| --- | --- |
| `workspace` | Existing `WorkspaceRead` object (`id`, `created_at`). |
| `snapshot_at` | UTC timestamp of the PostgreSQL aggregation statement. |
| `active_products` | Count of active products. |
| `known_balances`, `missing_balances` | Counts of active products with and without a recorded balance. Their sum equals `active_products`. |
| `stock_by_unit` | One row per exact recorded base unit, ordered by unit. A row has `base_unit`, `products`, `known_products` and `on_hand`. |
| `low_stock` | Observed count with a positive known balance at or below a known reorder threshold. |
| `open_orders` | Count of distinct ordered or partially received orders with at least one line whose ordered quantity exceeds received plus cancelled quantities. Includes historical order lines for archived products. |
| `health` | Counts for `healthy`, `low`, `out` and `unknown`. Their sum equals `active_products`. |
| `recent_movements` | Up to five workspace movements, ordered by descending `occurred_at` and descending UUID. |
| `availability` | Availability of `products`, `stock`, `low_stock`, `open_orders`, `health` and `recent_activity`. Each value is `ready`, `partial` or `unavailable`. |
| `historical_comparisons_available` | `false` in Phase 5.6. |

Counts and individual signed movement quantities remain safe JSON integers. Unit sums are nonnegative integer strings because multiple individually safe balances can exceed JavaScript's safe integer limit. `on_hand` sums only recorded balances in that unit and is null if none are recorded. An empty active catalog has zero counts and no unit rows. The API preserves exact base unit names without conversion or case folding.

Health follows the first applicable rule in this order.

1. Missing balance → unknown.
2. Recorded zero → out of stock.
3. Positive balance and missing threshold → unknown.
4. Positive balance at or below known threshold → low stock.
5. Positive balance above known threshold → healthy.

Stock coverage uses the known-balance count. Low-stock coverage uses the sum of healthy, low and out classifications. For both metrics, complete coverage is `ready`, some coverage is `partial` and no coverage of a nonempty catalog is `unavailable`. The observed low count remains numeric in the response, but the UI displays it only when coverage exists. Empty catalogs are ready. Health counts include unknown in the denominator. Products, open orders, health and movement history are ready in successful responses, including legitimate zero counts and empty history.

Each recent movement includes `id`, `product_id`, `product_name`, `sku`, `base_unit`, `movement_type`, `quantity_delta`, `occurred_at`, and nullable `transaction_reference`, `reason`, `purchase_receipt_id`, `purchase_receipt_reference` and `purchase_order_reference`. Movement types are `opened`, `received`, `shipped` and `adjusted`. Opening quantities are nonnegative. Ordinary receipts are positive, shipments negative and adjustments signed. Current product metadata is used for active and archived products. Receipt and order references resolve from the recorded receipt item link. Actor identifiers are omitted.

Operational metrics represent a current database statement snapshot. Date-filtered historical reporting, comparative KPIs, demand estimation, forecasts, risk scores and replenishment recommendations require additional data. Shipments alone cannot establish customer sales or unconstrained demand.

## Forecast readiness

Phase 8.1 adds `GET /api/v1/forecasts/readiness?product_id=<uuid>&forecast_origin=2025-01-28`. The optional origin defaults to the last closed UTC business date. The authenticated read-only route resolves workspace ownership and returns private no-store readiness counts, coverage and reason codes. No inventory movements are converted into sales. Missing customer-sales observations return `insufficient_data`; a confirmed complete 28-day window can be ready. Product base-unit changes also return 409 once any daily-sales history exists. See [Forecasting foundation](FORECASTING.md#authenticated-read-only-api) for the exact domain and response contract.

### Sales history and ingestion

The private `/api/v1/sales` routes support paged effective observations, manual recording, bounded CSV preview/atomic commit, batch metadata and append-only corrections. Existing confirmed-session and write-origin protections extend to the same-origin inventory proxy. The existing readiness route reports eligible days and their user-attested or legacy recorded-verification breakdown. All input fields, routes, status codes and CSV validation rules are documented in [Forecasting](FORECASTING.md#phase-82--recording-and-import).

### MA(28) forecast

GET `/api/v1/forecasts` accepts product_id and optional completed UTC forecast_origin. The verified ES256 subject must own the product. It returns private readiness metadata plus a nullable forecast containing 28 expected daily quantities, base units and exact horizon total. The browser proxy supports the corresponding GET at `/api/inventory/forecasts`. See [response fields, precision, status codes and reproduction commands](FORECASTING.md#phase-83--on-demand-customer-ma28).

The optional `strategy` defaults to `ma28`. An explicit `lightgbm` request returns [model unavailability and separate sales readiness](FORECASTING.md#phase-84--controlled-challenger) for an authorized product. No research predictions are served.

### Phase 8.6 forecast snapshot

GET `/api/v1/forecasts?product_id=<uuid>&forecast_origin=YYYY-MM-DD&include_history=true` adds ordered `history` entries with `business_date`, `units_sold` and `revision` only. Expect 28 rows when ready, an empty array for insufficient data and no history on the disabled challenger response. False or omitted preserves the original response. Boolean query spellings are lowercase. Duplicate forecast parameters return 422. The same-origin proxy and client validate the combined contract. See [audit and consistency semantics](FORECASTING.md#phase-86--final-integration-audit).

### Phase 9.1 planning readiness

Authenticated `GET /api/v1/replenishment/readiness?product_id=<uuid>` returns physical on-hand evidence, committed inbound, supplier terms, nested MA(28) eligibility and planning blockers. Requires ES256 owner identity. No workspace parameter, writes, order suggestions or probabilities. See [response fields, error codes and policies](REPLENISHMENT.md).

### Phase 9.2 planning inputs

Each route below uses `/api/v1/replenishment/` and requires exactly `?product_id=<uuid>`. All use ES256 workspace-owner authorization and private, no-store responses. The same-origin proxy uses `/api/inventory/replenishment/` with the same suffix.

| Method and suffix | Schema and effect |
|---|---|
| GET `policies` | `PolicyResult` with nullable latest `PolicyRead`, including approval identity, time, revision and terms snapshot |
| PUT `policies` | Complete `PolicyWrite` with explicit approval, selection, unit, timestamp, settings and expected revision. Returns the new `PolicyResult` with HTTP 200. Reload on 409. |
| GET `inbound` | `Schedule` with product, UTC day, unit, totals, issues and reconciled `InboundLine` entries |
| GET `readiness` | `PlanningReadiness` retains the original evidence and adds revision, stock basis and hypothetical delivery date. Inspect all blockers even for an approved policy. |

Missing credentials return 401, foreign resources 404 and invalid inputs 422. See [the approval example and full field semantics](REPLENISHMENT.md#supplier-approval-and-policy-revisions). Do not send workspace or actor IDs.

### Phase 9.3 recommendation

`GET /api/v1/replenishment/recommendations?product_id=<uuid>` returns one owner-scoped `Recommendation`. The browser uses `GET /api/inventory/replenishment/recommendations` with the same query. No strategy, origin or workspace overrides. HTTP 200 can carry a blocked or unavailable result. Only the two ready states have a numeric quantity. See [result schema, exact fractions and warning semantics](REPLENISHMENT.md#recommendation-api). Existing ES256, private caching and error rules apply. This operation cannot place an order.

### Phase 9.4 read-only exposure

| Method | Path | Result |
|---|---|---|
| GET | `/api/v1/replenishment/exposure?product_id=<uuid>` | `Exposure` with original evidence, assumptions, blockers and nullable baseline |
| POST | `/api/v1/replenishment/simulations?product_id=<uuid>` | `SimulationRequest` in, `Exposure` with paired baseline and up to three comparisons out |

Both require ES256 owner authorization and private, no-store responses. POST performs calculations only and returns 200 on successful evaluation. Essential missing evidence yields a structured blocked or unavailable result, with no daily projection. Never convert that state to zero exposure. The [request shape and adjustment rules](REPLENISHMENT.md#simulation-contract) include the current policy revision and planning date. A stale date or mismatched existing revision returns 409. Reload before retrying. No tenant, forecast origin or model overrides.

Authentication failure returns 401. Absent and foreign products return 404. Invalid combinations, unexpected fields, unknown delivery IDs and incompatible supplier, quantity or unit choices return 422 on otherwise eligible evidence. The JSON stream limit is 8 KiB (413 for excess, 415 for non-JSON). The proxy at `/api/inventory/replenishment/…` additionally requires a trusted POST origin (403). Do not send session or bearer material in scenario inputs.

### Phase 9.5 dashboard evidence

No additional endpoint or migration. Linked supplier terms now include `supplier_name` from the existing scoped supplier join. The recommendation calculation splits `extra_units` into `minimum_extra_units` (positive gap to supplier minimum) and `multiple_extra_units` (remaining rounding). Both use exact nonnegative integer or rational strings. Zero gap needs neither adjustment. Withheld recommendations expose no rounding values. The same fields travel in exposure and simulations. Rebuild the API before using the updated typed client.

The dashboard reads exposure on selection or refresh, PUTs only a reviewed policy, and sends one read-only simulation POST per comparison. Local scenario names never enter the request. The proxy preserves private, no-store responses. A 401 ends the client session view, 403 rejects untrusted writes, 409 requires a refreshed review, 413 rejects more than 8 KiB and 422 rejects unsupported inputs. See [the workflow](REPLENISHMENT.md#phase-95-replenishment-intelligence).
