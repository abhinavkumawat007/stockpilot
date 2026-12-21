# Phase 9.1 — Planning readiness

## Read-only API

`GET /api/v1/replenishment/readiness?product_id=<uuid>` accepts exactly one product ID. Use the normal Supabase ES256 bearer token over a trusted connection. No workspace ID, origin override, supplier, policy or strategy is accepted. The server resolves the verified subject's owner workspace through the product join. A read never provisions a workspace. The response and handled errors use `Cache-Control: private, no-store`.

| HTTP | Meaning |
|---|---|
| 200 | Authorized assessment, including missing business data |
| 401 | Missing or invalid credentials |
| 404 | Same response for absent and foreign products |
| 422 | Malformed, absent, repeated or extra parameters |
| 503 | Identity verification unavailable |

Unexpected database errors use the existing sanitized error handler. Operational failures are not interpreted as empty supply. There is no new browser route or proxy entry in this phase. The typed FastAPI schema is available through OpenAPI.

| Response field | Semantics |
|---|---|
| `product_id`, `base_unit`, `business_date_utc` | Exact product identity and unit, UTC calendar day of the check |
| `status`, `reason_codes` | Currently always `blocked` with all detected blockers, in stable order |
| `on_hand` | Recorded physical ledger balance. Null means no opening balance. Integer zero means a known empty balance. A physical count could still differ. |
| `reserved_units`, `available_to_promise`, `inventory_position` | Null until allocations, commitments and planning semantics are established |
| `inbound` | `confirmed_units` is an exact nonnegative decimal integer string in product units, or null when unsafe. `undated_lines` and `overdue_lines` count positive outstanding lines, or null if invalid. See `issues` below. |
| `suppliers`, `preferred_supplier_id` | Linked terms ordered by supplier UUID. No preference exists. |
| `forecast_readiness` | Existing [MA(28) eligibility](FORECASTING.md) including UTC origin, source coverage, missing days, reasons and next action |
| `policy_status` | `unconfigured`. A reorder threshold is a current stock classification input, not approved safety stock. |

MA(28) uses the last 28 completed UTC business dates ending yesterday and the highest effective correction for each date. Complete attested or verified customer sales count, including explicit zeros. A zero sale does not prove a stockout. Missing observations, shipments and stock adjustments cannot fill gaps. Planning checks eligibility only. No predictions, probabilities, order quantities or purchase orders are produced.

## Inventory and inbound

Physical on hand already includes committed receipts. Reservations would earmark a subset of physical stock. Available-to-promise requires rules for allocations, backorders and time-phased commitments. A planning position would additionally depend on which future receipts qualify by a policy cutoff. Neither can be inferred from physical stock plus all open orders. There is no reservation ledger or approved zero-reservation assumption.

| Purchase state | Treatment |
|---|---|
| draft | Proposed purchase only, excluded |
| ordered | Submitted purchase. Count the positive outstanding remainder. Submission does not prove vendor acceptance. |
| partially_received | Same calculation on each product line. A fully received line contributes zero even when other items remain open. |
| received | Excluded. Receipt stock was already posted. |
| cancelled | Excluded. Previous receipts remain in stock and cancellation closes the unreceived remainder. |

For each scoped open line, compute ordered minus received minus cancelled. Aggregate receipt items once per line to check the posted received counter. Never subtract receipts a second time. Only matching product base units are additive. The receipt workflow already updates stock movements, balances, line counters and order state transactionally with idempotent replay. No re-posting occurs in planning.

An empty set is confirmed inbound "0" even when physical stock is unknown. An expected delivery date is an estimate. Missing or past estimates on positive outstanding lines block time-based use but preserve committed quantity. Today is not overdue. No arrival is imputed from lead time. `inbound.issues` reports `unit_mismatch`, `receipt_mismatch`, `invalid_order_state` or `line_limit`. Any such issue withholds the entire inbound total. Closed historical orders are excluded from this check.

## Suppliers and blockers

Supplier terms expose supplier ID, active flag, `lead_time_source=supplier_product`, nullable configured days, status, terms update timestamp and minimum order quantity. The existing database permits 0–3650 whole days including zero. Missing means no configured duration. Invalid values are rejected at write and flagged defensively on read. The timestamp covers the whole link. It cannot establish the age of the lead-time observation. No freshness threshold, vendor operating calendar, reliability or variability is available. A future policy must confirm whether elapsed calendar days apply or supply a named business calendar and cutoff rules. Never silently treat one convention as the other.

Active means catalog-enabled, without any promise of capacity. Existing purchase history alone does not create a supplier-product relationship. Multiple active links require explicit selection. A single link does not grant approval either. No cost or shortest-lead ranking is applied. The stored minimum can reflect the purchasing default of one. Terms have no independent pack unit, so confirm applicability to the current base unit before ordering.

| Reasons | Resolution |
|---|---|
| `product_archived`, `unsupported_unit` | Review active state or reconcile exact unit labels. No automatic conversion. |
| `unknown_stock` | Establish an authorized opening count. |
| `insufficient_sales_history` | Follow the nested coverage reasons and correct or record genuine sales. |
| `supplier_missing`, `supplier_inactive`, `supplier_choice_required` | Configure active terms and approve a source. |
| `lead_time_missing`, `lead_time_invalid` | Review affected active candidates. A missing lead time is not zero. |
| `supplier_limit`, `unavailable_supply_data` | Resolve excessive fan-out or reconcile line issues. Never plan on a partial total or candidate list. |
| `delivery_date_missing`, `delivery_overdue` | Obtain an updated delivery estimate. |
| `reservations_untracked`, `policy_incomplete` | Resolve outstanding availability assumptions and approve policy. These always apply in this release. |

## Consistency and limits

Use a fresh request session. Before any SELECT, set the transaction to PostgreSQL REPEATABLE READ, READ ONLY. The first owner and balance lookup establishes the snapshot. Three other SELECTs read effective sales, open supply with grouped receipts, and supplier terms. No row locks or writes. The snapshot ends at session close. Unrelated HTTP requests need not share it. Result bounds are one product, 28 dates, 500 open product lines and 50 supplier links. Both caps use one overflow sentinel and reject incomplete evidence. These are read safeguards, not business policy. Database work still depends on underlying matching revisions and receipts.

A separate connection committed a receipt after the first SELECT. The pending response retained 2 on hand and 10 outstanding. The next check saw 5 and 7. Replaying the same receipt left 5 and 7. A further delivery reduced outstanding to 5, and cancellation preserved 7 on hand with no outstanding supply. The tests also exercise unknown and known zero, inactive/multiple suppliers, absent/zero lead times, mismatched units, inconsistent receipt evidence, foreign resources and independently ready sales.

## Phase 9.2 handoff

Define a versioned policy with explicit approval scope and effective time before computing any recommendation.

| Policy input | Present evidence and unresolved choice |
|---|---|
| Target and quantity basis | Workspace product, exact base unit and recorded stock exist. Confirm conversion, allocation, backorder and reservation rules. |
| Supplier and lead time | Choose an active linked supplier, confirm terms freshness, duration, day basis and uncertainty treatment. |
| Forecast | Record UTC origin, model/version and eligible horizon. No automatic extrapolation beyond 28 days. |
| Safety stock | Require an approved method and parameters. Specify service metric and target if applicable. No inferred default. |
| Order constraints | Confirm supplier minimum, pack size, order multiple and rounding policy in the product unit. |
| Review | Configure review cadence and the planning cutoff. |
| Inbound | Capture included order lines, remaining quantities, expected dates and rules for undated, late and uncertain deliveries. Recheck before any future action. |

No policy store or schema change is needed to expose current gaps. Designing the approval workflow and acting on supply are outside this release.

## Verification and reproduction

From the repository root, with Docker running, use a dedicated temporary PostgreSQL instance. Do not point these tests at the normal database.

```bash
docker build --target test -t stockpilot-phase91-test backend
docker run --rm -d --name stockpilot-91-postgres-test --network none \
  --tmpfs /var/lib/postgresql/data -e POSTGRES_DB=stockpilot_test \
  -e POSTGRES_USER=stockpilot_test -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine
until docker exec stockpilot-91-postgres-test pg_isready -h 127.0.0.1 -U stockpilot_test; do sleep 1; done
docker run --rm --network container:stockpilot-91-postgres-test \
  -e INVENTORY_TEST_DATABASE_URL=postgresql+psycopg://stockpilot_test@127.0.0.1/stockpilot_test \
  stockpilot-phase91-test python -m pytest -q -s
docker stop stockpilot-91-postgres-test
(cd frontend && npm run lint && npx tsc --noEmit && npm run build && npm run test:e2e)
ENVIRONMENT=test STOCKPILOT_M5_RESEARCH=1 OMP_NUM_THREADS=2 ml/.venv/bin/python -m pytest -q -W error::FutureWarning \
  ml/tests/test_m5_challenger.py \
  ml/tests/test_m5_baselines.py \
  ml/tests/test_m5_final.py::test_json_input_schema_and_observation_validation \
  ml/tests/test_m5_direct.py::test_missing_sales_price_and_unseen_category_preservation \
  ml/tests/test_m5_direct.py::test_reject_history_after_cutoff_target_dated_features_and_inconsistent_ids \
  ml/tests/test_m5_direct.py::test_clipping_negative_and_rejecting_nonfinite_predictions
```

The final command requires the existing authorized private development fixtures and pinned ML environment. It runs only the selected contract tests. The evaluation holdout stays sealed.

- PostgreSQL backend passed 114 tests including six readiness cases. The first targeted run had two rejected synthetic fixtures because a fixed verification timestamp preceded the current sales window. Using the actual fixture creation time resolved both without relaxing validation.
- Frontend passed 45 production and 54 local-provider tests, strict TypeScript and build. ESLint had the existing TanStack React Compiler warning only. The selected ML contracts passed 45 tests.
- Twenty local TestClient requests with 28 verified dates, one open order and a known balance measured 3.976 ms median including response validation by the test helper. Each successful check executed one transaction setup statement and four reads. This is a small isolated sample without hosted JWKS latency or load testing.
- The local API-only rebuild returned system readiness 200 and anonymous planning denial 401 with private, no-store. OpenAPI lists HTTPBearer and only product_id. Alembic history ends at 0006_sales_ingestion with no drift. Counts and aggregate fingerprints matched before and after across 12 operational tables. Hosted-account and manual screen-reader acceptance from Phase 8 remain pending.
