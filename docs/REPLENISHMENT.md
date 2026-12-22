# Replenishment planning through Phase 9.5

## Readiness API

`GET /api/v1/replenishment/readiness?product_id=<uuid>` accepts exactly one product ID. Use the normal Supabase ES256 bearer token over a trusted connection. No workspace ID, origin override, supplier, policy or strategy is accepted. The server resolves the verified subject's owner workspace through the product join. A read never provisions a workspace. The response and handled errors use `Cache-Control: private, no-store`.

| HTTP | Meaning |
|---|---|
| 200 | Authorized assessment, including missing business data |
| 401 | Missing or invalid credentials |
| 404 | Same response for absent and foreign products |
| 422 | Malformed, absent, repeated or extra parameters |
| 503 | Identity verification unavailable |

Unexpected database errors use the existing sanitized error handler. Operational failures are not interpreted as empty supply. The typed FastAPI schema is available through OpenAPI.

| Response field | Semantics |
|---|---|
| `product_id`, `base_unit`, `business_date_utc` | Exact product identity and unit, UTC calendar day of the check |
| `status`, `reason_codes` | `blocked` with all detected blockers, or `ready` when none remain. This checks inputs only. |
| `on_hand` | Recorded physical ledger balance. Null means no opening balance. Integer zero means a known empty balance. A physical count could still differ. |
| `reserved_units`, `available_to_promise`, `inventory_position` | Null until allocations, commitments and planning semantics are established |
| `inbound` | `confirmed_units` is an exact nonnegative decimal integer string in product units, or null when unsafe. `undated_lines` and `overdue_lines` count positive outstanding lines, or null if invalid. See `issues` below. |
| `suppliers`, `preferred_supplier_id` | Linked terms ordered by supplier UUID. The latest explicitly chosen supplier ID remains visible even if stale. Null before approval. |
| `forecast_readiness` | Existing [MA(28) eligibility](FORECASTING.md) including UTC origin, source coverage, missing days, reasons and next action |
| `policy_status`, `policy_revision` | `unconfigured` with null revision, `approved` or `stale` with the latest revision. Approval alone cannot clear blockers. |
| `planning_stock_basis` | `owner_attested_on_hand` for a current no-reservations declaration. Otherwise null. Check `on_hand` separately. |
| `estimated_delivery_date` | Hypothetical placement today with current approved calendar terms. Otherwise null. |

MA(28) uses the last 28 completed UTC business dates ending yesterday and the highest effective correction for each date. Complete attested or verified customer sales count, including explicit zeros. A zero sale does not prove a stockout. Missing observations, shipments and stock adjustments cannot fill gaps. The readiness endpoint checks eligibility only. The separate recommendation endpoint performs the periodic-review calculation. Neither creates an order.

## Inventory and inbound

Physical on hand already includes committed receipts. Reservations would earmark a subset of physical stock. Available-to-promise requires rules for allocations, backorders and time-phased commitments. A planning position would additionally depend on which future receipts qualify by a policy cutoff. Neither can be inferred from physical stock plus all open orders. There is no reservation ledger. See the explicit owner assumption below.

| Purchase state | Treatment |
|---|---|
| draft | Proposed purchase only, excluded |
| ordered | Submitted purchase. Count the positive outstanding remainder. Submission does not prove vendor acceptance. |
| partially_received | Same calculation on each product line. A fully received line contributes zero even when other items remain open. |
| received | Excluded. Receipt stock was already posted. |
| cancelled | Excluded. Previous receipts remain in stock and cancellation closes the unreceived remainder. |

For each scoped open line, compute ordered minus received minus cancelled. Aggregate receipt items once per line to check the posted received counter. Never subtract receipts a second time. Only matching product base units are additive. The receipt workflow already updates stock movements, balances, line counters and order state transactionally with idempotent replay. No re-posting occurs in planning.

An empty set is confirmed inbound "0" even when physical stock is unknown. An expected delivery date is an estimate. Missing or past estimates on positive outstanding lines block time-based use but preserve committed quantity. Today is not overdue. No arrival is imputed from lead time. `inbound.issues` reports `unit_mismatch`, `receipt_mismatch`, `invalid_order_state` or `line_limit`. Any such issue withholds the entire inbound total. Closed historical orders are excluded from this check.

`GET /api/v1/replenishment/inbound?product_id=<uuid>` returns the same aggregate fields at the top level, plus product ID, UTC business date, base unit and `lines`. Each positive remainder has order and supplier IDs, order status, base unit, ordered, received, cancelled and outstanding quantities, nullable expected delivery date and `delivery_status` (`scheduled`, `overdue` or `unknown`). Sort by expected date, undated last, then order UUID. Overdue units are still outstanding. All suppliers contribute regardless of the preferred source. On any reconciliation issue, the list is empty and counts and total are null. Check issues before interpreting an empty list.

## Supplier approval and policy revisions

All seven operations require the same owner identity and single product query parameter as readiness. Use the typed `planning` client in `frontend/components/inventory/planning.ts` through `/api/inventory/replenishment/…`. The proxy checks the session and validates response shapes. PUT requires an accepted same-origin request and a JSON body within 32 KiB. The [planning dashboard](#phase-95-replenishment-intelligence) includes the policy editor and recommendation breakdown.

1. Read `planning.readiness(productId)` for the unit and linked candidates. Choose an active supplier explicitly, even with only one candidate. Review lead time and minimum quantity. Keep the exact timestamp string, including sub-millisecond precision.
2. Read `planning.policy(productId)` via `GET /api/v1/replenishment/policies?product_id=<uuid>`. The result contains `product_id` and either null `policy` or the last approval, including supplier, unit, settings, terms timestamp, lead days, minimum quantity, revision, approving subject and database timestamp. Use readiness to check current validity.
3. After owner approval, call `planning.approve(productId, payload)` via PUT at the same URL. Supply every field. This example illustrates the shape only. Replace placeholders and choose actual values explicitly.

```json
{
  "supplier_id": "<selected supplier UUID>",
  "base_unit": "each",
  "terms_updated_at": "<exact timestamp from readiness.suppliers>",
  "expected_revision": 0,
  "approved": true,
  "lead_time_basis": "calendar_days",
  "review_days": 7,
  "safety_stock_units": 0,
  "order_multiple": 1,
  "reservation_mode": "strict"
}
```

Use revision 0 for creation, otherwise the current revision. A successful PUT returns the GET shape with a new immutable revision. A 409 requires a fresh read and owner review, including after an uncertain write response. Stale terms, missing links or lead times, inactive records, changed units and competing updates cannot silently replace an approval. Foreign resources return 404. Invalid fields, workspace overrides and absent approval return 422. No automatic retries or changes to purchase orders.

Review cadence is 1–3650 calendar days. Fixed safety stock is an owner input of zero or more whole base units. The order multiple must be positive. Both use the JavaScript safe integer limit. The server snapshots the minimum from the link. There is no pack conversion, service target, computed buffer or threshold-derived default.

- `strict` requires reservation evidence and stays blocked today.
- `owner_attests_no_reservations` declares that this product has no business reservation or allocation process. The owner and approval time identify the declaration. A current declaration permits using known physical stock as a labeled assumption. It never measures reserved stock or populates ATP or inventory position. Supersede with a strict revision if the assumption changes.
- `calendar_days` adds the configured duration to today's UTC date, counting weekends and crossing month and year boundaries. Zero means today. Yesterday remains the forecast origin. No order cutoff or vendor capacity is implied. `business_days` records intent but blocks calculation until an approved calendar exists, including for zero days. Neither choice replaces an order's recorded delivery estimate.

## Suppliers and blockers

Supplier terms expose supplier ID, active flag, `lead_time_source=supplier_product`, nullable configured days, status, terms update timestamp and minimum order quantity. The existing database permits 0–3650 whole days including zero. Missing means no configured duration. Invalid values are rejected at write and flagged defensively on read. The timestamp covers the whole link. It cannot establish the age of the lead-time observation. No freshness threshold, vendor operating calendar, reliability or variability is available. Recheck the selected link timestamp, duration and minimum on each assessment. Even an unrelated terms edit requires review. Unselected alternatives do not override the choice.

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
| `reservations_untracked`, `policy_incomplete` | Resolve outstanding availability assumptions and approve policy. |
| `supplier_unlinked`, `order_constraints_missing` | Restore or choose a valid source with current ordering terms and approve again. |
| `terms_changed` | Review the latest supplier terms and approve a new revision. |
| `business_calendar_unavailable` | Business-day estimates are unsupported. Do not substitute a weekday heuristic. |

## Consistency and limits

Use a fresh request session. Before any SELECT, set the transaction to PostgreSQL REPEATABLE READ, READ ONLY. The first owner and balance lookup establishes the snapshot. Four other SELECTs read effective sales, open supply with grouped receipts, the newest policy and supplier terms. No row locks or writes. The snapshot ends at session close. Unrelated HTTP requests need not share it. Result bounds are one product, 28 dates, 500 open product lines and 50 supplier links. Both caps use one overflow sentinel and reject incomplete evidence. These are read safeguards, not business policy. Database work still depends on underlying matching revisions and receipts.

A separate connection committed a receipt after the first SELECT. The pending response retained 2 on hand and 10 outstanding. The next check saw 5 and 7. Replaying the same receipt left 5 and 7. A further delivery reduced outstanding to 5, and cancellation preserved 7 on hand with no outstanding supply. The tests also exercise unknown and known zero, inactive/multiple suppliers, absent/zero lead times, mismatched units, inconsistent receipt evidence, foreign resources and independently ready sales.

## Phase 9.3 periodic review

Treat today (UTC) as a hypothetical review instant. This is an on-demand calculation, with no stored review anchor or assertion that a review is due. Following the [periodic review target convention](https://scm.ncsu.edu/scm-articles/article/periodic-review-system-inventory-management-models-a-tutorial), cover lead time L plus the interval R until the next review. An order placed at that next review would arrive on day L + R. The following timing and coverage rules are explicit StockPilot assumptions.

- Day 0 is today. Use the existing MA(28) projection from yesterday's completed UTC origin. Require every target date from day 0 through H − 1, H = L + R ≤ 28. Do not prorate today's expected sales or infer future actuals. Sales can be supply constrained.
- Assume scheduled deliveries are usable **before** that day's expected sales. A new order would arrive on day L, including today for L = 0. This is a day-level convention without intraday guarantees. Count positive reconciled remainders from all suppliers in [today, today + H). Exclude the next cycle's arrival day. Missing or overdue dates block the result.
- D is the exact MA(28) daily expectation. Lead-time demand is D × L and review demand is D × R. SS is owner-configured fixed safety stock in whole base units, including explicitly approved zero. The reorder point D × L + SS is a continuous-review reference only. Compare physical on-hand to it separately. A positive order can be indicated at or above that point.
- Periodic target = D × H + SS. Gap = max(0, target − owner-attested planning stock − eligible inbound). The only supported planning stock is known physical on-hand under the explicit no-reservations declaration. No measured reservations, ATP or inventory position is inferred.
- For a positive gap use M × ceil(max(gap, MOQ) / M). M denotes a whole-unit multiple starting at zero, not a pack conversion. Zero gap incurs no minimum. Preserve exact fractions until this final ceiling. Block quantities beyond the purchase-line limit.
- Compare cumulative sales to dated supply on every day, including the candidate quantity only from day L. Report possible shortfalls before arrival or despite the proposed order. A zero gap with an uncovered day is blocked for manual timing review. A positive quantity addresses the period total only. No service guarantee, probability or optimality follows.

## Recommendation API

`GET /api/v1/replenishment/recommendations?product_id=<uuid>` uses the same authorization and parameter rules as readiness. Use `planning.recommendation(productId, signal)` through the authenticated same-origin proxy. Do not combine separate policy, stock and forecast calls. The server computes the complete response from one snapshot. Use the outer status even when the embedded readiness assessment is ready.

| Status | Meaning |
|---|---|
| `ready_with_recommendation` | Positive whole-unit `recommended_quantity` at this hypothetical review. Always check timing warnings before acting. |
| `ready_no_order_needed` | Zero quantity, zero gap and no uncovered day under the stated assumptions. |
| `blocked` | Null quantity. Resolve `blockers` before relying on the result. |
| `unavailable` | Null quantity. The MA(28) engine failed or returned inconsistent estimates. Service and authorization failures still use HTTP errors. |

- `readiness` provides product ID, unit, planning date, physical balance, forecast origin, owner assumption, supplier selection and freshness. Compare the approved `policy` with the live `readiness.suppliers`. A stale policy is historical evidence only. The timestamp detects changes, without certifying supplier reliability or terms age.
- `policy` supplies the approved revision, basis, L, R, SS, MOQ and M. `protection_days` is null without a calendar policy. `model_name` and `model_version` identify the selected MA(28) contract even if forecasting is blocked.
- `inbound_lines` retains dated, overdue and unknown evidence when reconciled. For usable data see `calculation.eligible_inbound` and `excluded_order_ids`. A reconciliation failure suppresses the lines and totals, with details in `readiness.inbound.issues`.
- `calculation` includes daily expectation, demand for both intervals, **Owner-configured fixed safety stock** label, planning stock, reorder point, strict below-point comparison, target, gap, extra units due to constraints, timing warnings and explanation. Exact quantities are strings such as `"7"` or `"113/28"` for repeating or fractional values. Physical balances, policy settings and final orders use safe JSON integers. No floating-point forecast is used for rounding.
- Existing readiness reasons carry through. `forecast_horizon_insufficient` blocks excess duration, stale origin or missing required targets. `forecast_unavailable` identifies an engine failure. `order_quantity_limit` and `delivery_timing_gap` retain the arithmetic for diagnosis but withhold the final quantity and rounding surplus. Never coalesce a null to zero.
- `shortfall_before_arrival` means expected cumulative sales exceed available dated supply before the candidate arrival. `shortfall_from_arrival_day` flags a gap on or after that date even with the calculated quantity. The check tracks cumulative expected sales without estimating lost sales. A warning may persist across both intervals.

**Independent synthetic example.** At four units/day, L = 3, R = 7, SS = 5, the reorder point is 17 and the periodic target is 45. With 21 on hand, no inbound, MOQ 2 and multiple 6, the gap and quantity are both 24. This illustrates why an on-hand balance above 17 can still justify a periodic order.

## Phase 9.4 deterministic coverage

Open **Inventory → View details → 28-day stock coverage**. Expand the disclosure to fetch the current baseline. The optional comparison changes only the projection. Reset discards the controls and fetches a fresh baseline, which can differ if operational data changed. There is no save or purchase action.

### Daily convention and interpretation

For an eligible product, planning starts today UTC. The forecast origin is yesterday. Validate all 28 consecutive MA(28) targets, including the dates beyond the policy's protection period. Do not extend the window. All figures use the product base unit. Starting stock is the recorded physical balance under the approved owner's no-reservations assumption. Measured reservations, ATP and inventory position remain null.

1. At review, take the current balance and treat today as one full expected sales day. No intraday proration or sales cutoff is available.
2. On its scenario placement date, schedule the hypothetical order with the approved calendar lead. Zero days means usable that same day for this calculation only.
3. Before expected sales, add confirmed outstanding quantities dated for the day and separately any hypothetical arrival. A delayed delivery moves **only** the selected order's remaining quantity for this product. The scenario's confirmed columns use the adjusted schedule. Original dates remain in `evidence.inbound_lines`. Exclude dates after day 28, including confirmed orders pushed outside the window.
4. Subtract the day's expected customer sales. For each date, net coverage is starting stock + cumulative confirmed receipts + cumulative hypothetical receipts − cumulative expected sales. The model estimates observed sales, which can be constrained by availability. Scenario changes never enter sales history.

The comparison is cumulative arithmetic. A negative value is a modeled supply deficit. It says nothing about physically negative stock, confirmed backorders or actual lost sales. Every later day has `conditional_after_deficit=true` even if the cumulative balance recovers. No shortage disposition has been approved. Date assumptions do not establish supplier reliability or a guaranteed arrival.

`negative_coverage` means at least one day strictly below zero. Otherwise `below_safety_stock` means at least one day strictly below the approved fixed buffer, and `covered` means neither occurred. Equality is not a breach. Each day carries both flags. The first negative date is nullable. Peak cumulative deficit equals max(0, −minimum end-of-day net coverage), never the sum of daily deficits. The count below the buffer includes negative days. The response gives the final net balance separately. No probability, cost estimate, severity score or service-level inference follows.

### Simulation contract

Use GET `/api/v1/replenishment/exposure?product_id=<uuid>` for the baseline and POST `/api/v1/replenishment/simulations?product_id=<uuid>` to compare alternatives. Both resolve the ES256 owner and run read-only. The POST response recomputes its own baseline and all cases from the same snapshot. Always compare its paired results. The earlier GET is not a persistent snapshot.

Example JSON shape with illustrative inputs. Substitute the current UTC planning date, policy revision and an eligible open order UUID for the selected product.

```json
{
  "planning_date": "2026-12-21",
  "policy_revision": 2,
  "scenarios": [
    {"demand_change_percent": 20},
    {"delay_order_id": "<open order UUID>", "delay_days": 3}
  ]
}
```

- Send 1–3 independent scenarios in one JSON body up to 8,192 bytes. An empty scenario object is a neutral comparison. There is no Cartesian expansion. The compact panel compares one case at a time.
- `demand_change_percent` is a whole percent from −100 through +100. The exact baseline daily fraction is multiplied by (100 + change) / 100. Omission leaves sales unchanged.
- A delay uses one in-window confirmed order ID and 1–28 calendar days. No delay leaves original arrivals intact. Undated or overdue supply blocks assessment. Fulfilled or cancelled lines cannot be delayed.
- To add one hypothetical order, include `order_quantity`, `order_date`, `supplier_id` and `base_unit` together. Use the linked approved supplier, exact unit, positive safe integer meeting MOQ and the approved multiple, and a placement date within the 28 dates. The panel can copy a positive suggestion as editable input. Its arrival is flagged and contributes nothing if beyond day 28. All three controls can be combined.
- `evidence` is the Phase 9.3 result with policy terms, supplier selection, unit, current balance, forecast origin, model/version, approval revision and original inbound lines. When essential evidence fails, `status` is blocked or unavailable, `baseline` is null and `comparisons` is empty. A timing gap or excessive suggested quantity alone can prevent an order recommendation while leaving the 28-day projection evaluable. No order is implicitly included.
- Each comparison includes hypothetical inputs, its own projection and changes in minimum coverage, peak deficit, last-day coverage and days below the threshold. Differences are scenario minus baseline. Exact quantities and changes use signed integer or rational strings. Each projection records excluded confirmed orders, adjusted delivery date, calculated hypothetical arrival and whether it falls outside the horizon.

## Phase 9.5 Replenishment Intelligence

1. Open `/dashboard/replenishment` from navigation, command search or Inventory → View details → 28-day stock coverage. Search by name or SKU. Search shows up to 100 active matches. Narrow it to find other products. A `product_id` deep link requires a separate authorized product lookup. Archived or inaccessible products cannot start a comparison. Nothing is created on entry.
2. Review the UTC planning day, origin, model, base unit and checklist. Use Inventory to record a count, Sales History to verify the prior 28 consecutive days, Suppliers for actual terms and Purchasing to reconcile receipts and dates. The checklist keeps known evidence visible. An unavailable count, blocked suggestion and recorded zero have different meanings.
3. Open **Planning policy**. Choose an active linked supplier with a configured lead time. Supplier records control the lead and MOQ. Select calendar days and set the review interval, fixed safety units and order multiple. Lead plus review must fit 28 dates for a suggestion. Strict mode remains blocked without reservation evidence. The owner alternative needs an explicit declaration on each approval. Choose **Review policy** and verify terms, then **Approve policy**. Local edits alone change nothing. Saving appends a revision with the owner, time and reviewed term timestamp. A 409 refreshes evidence and requires another review. Existing POs are unchanged.
4. Distinguish recorded physical units and outstanding confirmed units across dates from the specific eligible arrivals in **Calculation breakdown**. No drafts, previously received quantities or hypothetical orders enter the baseline. Check delivery dates, outstanding balances and warnings. Missing or overdue dates require review. A positive target gap is raised to MOQ and then rounded up to the order multiple. Only an evaluated zero means no order is needed. A timing gap or an excessive order can withhold a suggestion even when coverage can be drawn.
5. Inspect **Projected Net Coverage** for exactly 28 end-of-day values starting today UTC. Daily sales are the exact MA(28) estimate. Receipts precede sales by assumption. Zero and the approved buffer are references. After the first deficit the dashed path is conditional. Negative net coverage is a modeled supply gap. It cannot establish physical shortages, lost sales, backorders, service levels or probabilities.
6. In **Scenario studio**, name up to three local drafts. Adjust sales by −100% to +100%, delay one scheduled in-window delivery by 1–28 calendar days and optionally try an order against the approved terms. Copying the suggestion fills an editable quantity and today's placement date. Manual dates must be within the horizon. Review original and shifted dates and hypothetical arrival in the comparison. Supply beyond the horizon contributes nothing. No scenario is submitted to Purchasing.
7. **Compare scenarios** returns a new baseline with all alternatives. Read the paired differences, minimum, first deficit, days below the buffer and delivery timing. A higher ending balance does not establish a better decision. Select baseline, one pair or all cases in the chart. The daily table follows that selection and retains exact fractions. Editing a draft clears comparisons. **Reset to baseline** discards drafts and rereads evidence.

Use **Refresh** after changes to supplier terms, sales, receipts or stock. There is no live subscription. Policy/date conflicts trigger a reload. A new comparison replaces the entire report and flags changed balance, expected sales or inbound lines. Corrections with identical totals may be indistinguishable. Product search, policy approval and earlier responses are separate requests. Only one simulation response establishes a common comparison snapshot.

## Verification and reproduction

From the repository root, with Docker running, use a dedicated temporary PostgreSQL instance. Do not point these tests at the normal database.

```bash
docker build --target test -t stockpilot-phase95-test backend
docker run --rm -d --name stockpilot-95-postgres-test --network none \
  --tmpfs /var/lib/postgresql/data -e POSTGRES_DB=stockpilot_test \
  -e POSTGRES_USER=stockpilot_test -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine
until docker exec stockpilot-95-postgres-test pg_isready -h 127.0.0.1 -U stockpilot_test; do sleep 1; done
docker run --rm --network container:stockpilot-95-postgres-test \
  -e INVENTORY_TEST_DATABASE_URL=postgresql+psycopg://stockpilot_test@127.0.0.1/stockpilot_test \
  stockpilot-phase95-test python -m pytest -q -s
# Optional isolated timing rerun after other suites finish
docker run --rm --network container:stockpilot-95-postgres-test \
  -e INVENTORY_TEST_DATABASE_URL=postgresql+psycopg://stockpilot_test@127.0.0.1/stockpilot_test \
  stockpilot-phase95-test python -m pytest -q -s \
  tests/test_exposure.py::test_exposure_performance
docker stop stockpilot-95-postgres-test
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

For the browser fixtures, use the [separate loopback ES256 and PostgreSQL setup](../README.md#test-the-inventory-workspace-end-to-end) including the final capture command. Run these suites sequentially with the authentication suite because they share ports. Never use an owner's workspace for fixture tests.

### Phase 9.1 baseline

- PostgreSQL backend passed 114 tests including six readiness cases. The first targeted run had two rejected synthetic fixtures because a fixed verification timestamp preceded the current sales window. Using the actual fixture creation time resolved both without relaxing validation.
- Frontend passed 45 production and 54 local-provider tests, strict TypeScript and build. ESLint had the existing TanStack React Compiler warning only. The selected ML contracts passed 45 tests.
- Twenty local TestClient requests with 28 verified dates, one open order and a known balance measured 3.976 ms median including response validation by the test helper. Each successful check executed one transaction setup statement and four reads. This is a small isolated sample without hosted JWKS latency or load testing.
- The local API-only rebuild returned system readiness 200 and anonymous planning denial 401 with private, no-store. OpenAPI lists HTTPBearer and only product_id. Alembic history ends at 0006_sales_ingestion with no drift. Counts and aggregate fingerprints matched before and after across 12 operational tables. Hosted-account and manual screen-reader acceptance from Phase 8 remain pending.

### Phase 9.2 verification

The backend command above includes `test_planning_performance` and the Phase 9.1 fixture. On local PostgreSQL 17, 20 in-process TestClient requests per operation used one synthetic product, a known balance, 28 verified dates, one selected supplier and one open order. Writes advanced the revision on every iteration. The table shows medians and raw response body sizes. Statement counts include read transaction setup.

| Operation | Median | SQL statements | Response bytes |
|---|---:|---:|---:|
| PUT policies | 2.940 ms | 6 | 495 |
| GET policies | 2.190 ms | 3 | 495 |
| GET inbound | 2.854 ms | 3 | 488 |
| GET readiness with policy | 4.543 ms | 6 | 1,253 |

On the original unconfigured fixture, readiness went from 3.976 ms to 4.654 ms with six statements instead of five. The extra SELECT retrieves the latest approval via the composite primary key. These are small local samples, with no hosted authentication or network latency. The Linux pytest process high-water mark through the planning benchmark was 154.08 MiB, including earlier tests and excluding the database. This does not measure incremental memory per request.

For browser integration use the [isolated inventory fixture instructions](../README.md#test-the-inventory-workspace-end-to-end) in a fresh disposable database, after the account suite releases port 3101. Start the fixture API once per database because the launcher inserts a fixed test owner. With the documented fixture exports in the frontend terminal, run these commands before stopping the fixtures.

```bash
npx playwright test --config tests/inventory/playwright.config.ts --browser chromium
npx playwright test --config tests/inventory/playwright.config.ts --browser webkit planning.spec.ts purchasing.spec.ts
```

- PostgreSQL passed 121 tests including migration round-trip and populated downgrade refusal. Competing approvals produced one 200 and one 409. Separate writes during a readiness read covered approval, supplier archive, receipt, cancellation and stock movement. Snapshot reads retained pre-commit evidence. Owner isolation, invalid tokens, no-store responses, unit and terms conflicts, attestation, business-day blocking, weekend, leap and year boundaries passed.
- The initial Chromium run had 21 failures with the isolated API unavailable. A fresh disposable fixture passed 22 Chromium and four targeted WebKit tests. Planning coverage runs the typed client via the signed-in browser request context, including write origin, revision conflicts, workspace override rejection and logout. No hosted account was used.
- Local API-only refresh applied `0007_replenishment_policy`. Readiness returned 200, OpenAPI listed all four methods and anonymous policy access returned 401 with private, no-store. Alembic detected no drift. Read-only counts and aggregate fingerprints matched for all 13 pre-existing operational tables. The policy table remained empty.
- Strict TypeScript and production build passed. ESLint reported the existing TanStack React Compiler warning only. The production and local-provider suites passed 45 and 54 tests respectively. The selected ML contract suite passed 45 tests. No training or sealed evaluation data was used.

### Phase 9.3 verification

- Passed 136 backend tests including 15 new recommendation cases. Nine independent mathematical examples cover reorder-point boundaries, approved zero, MOQ, exact and fractional rounding, repeating means and safe-integer limits. The PostgreSQL cases exercise dated supply, partial receipt replay, policy conflicts and invalidation, unknown balances, 28 versus 29 days, authentication, workspace denial, repeated parameters, private caching, simulated engine failure and omitted targets. The snapshot test compares complete responses across interleaved commits.
- Passed 45 production frontend, 54 local-provider, 22 Chromium inventory, four targeted WebKit and 45 ML contract tests. The browser fixture exercised blocked and positive responses via the typed client's transport and authenticated request context, then checked anonymous denial. TypeScript and production build passed. ESLint retained the TanStack React Compiler warning. No hosted owner test, training or sealed evaluation access.
- Local API refresh at unchanged head `0007_replenishment_policy` returned readiness 200, HTTPBearer OpenAPI security, anonymous 401 with private, no-store and no Alembic drift. Aggregate fingerprints and counts for 13 pre-existing operational tables matched before and after. No normal workspace fixture was created.

The full run overlapped browser tests and measured 4.741, 8.771 and 7.601 ms for zero, one and 50 open lines. The isolated rerun below used 20 TestClient requests per row with 28 verified synthetic days of four units each, five on hand, L = 2, R = 7 and two units per open order due today. Calculation timing includes dated classification, arithmetic, cumulative checks and breakdown construction. It excludes evidence collection, projection and HTTP serialization.

| Open lines | HTTP median | Calculation median | Raw response | Linux process peak RSS |
|---:|---:|---:|---:|---:|
| 0 | 4.610 ms | 22.58 µs | 2,586 B | 119.27 MiB |
| 1 | 4.566 ms | 22.10 µs | 2,887 B | 119.77 MiB |
| 50 | 5.772 ms | 23.96 µs | 17,657 B | 120.14 MiB |

All three sizes executed one transaction setup and five read statements, with identical response bytes across repeats. The Phase 9.2 readiness benchmark was 4.543 ms and the same readiness fixture here measured 4.526 ms. The recommendation fixture has different sales and delivery evidence. These timings describe local samples only. RSS includes pytest and earlier fixture allocations, excludes PostgreSQL and does not estimate per-request memory.

### Phase 9.4 verification

The isolated PostgreSQL 17 fixture used five starting units, four expected units per day and two units per open line distributed across the 28 dates. Each row below represents 20 local TestClient calls with byte-identical responses. Zero scenarios is GET. The single POST scenario adds 20% demand, delays one delivery four days and places six hypothetical units today. Three scenarios additionally test −20% demand and a separate 12-unit order. All sizes used one transaction setup and five reads. Pure timing is per 28-day `project` invocation, including DTO construction. It excludes eligibility, comparison, network and serialization. RSS is the Linux pytest process high-water mark including earlier tests and fixture allocations, excluding PostgreSQL.

| Open lines | Alternatives | Median HTTP | Median projection | Response bytes | Peak RSS |
|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 4.518 ms | 100.9 µs | 12,726 | 126.24 MiB |
| 1 | 1 | 4.789 ms | 99.5 µs | 22,703 | 126.49 MiB |
| 1 | 3 | 4.944 ms | 98.4 µs | 42,321 | 126.74 MiB |
| 50 | 0 | 5.723 ms | 108.9 µs | 28,782 | 127.36 MiB |
| 50 | 1 | 5.967 ms | 108.5 µs | 38,787 | 127.36 MiB |
| 50 | 3 | 6.840 ms | 111.0 µs | 58,496 | 127.36 MiB |

These are the focused exposure suite measurements. The full backend run overlapped browser work and recorded HTTP medians between 5.708 and 9.599 ms. Neither run estimates production latency or hosted identity verification costs.

- All 151 backend tests passed, including 15 exposure cases. A synthetic 280-unit start with ten sales/day ended exactly at zero. A +20% adjustment ended at −56 after five negative days. In a separate test a day-28 delivery restored net coverage to 65 after a peak cumulative deficit of 130. Later days remained conditional. A combined adjustment shifted that delivery out of range, added three same-day units and ended at −160.
- The local API returned readiness 200 and anonymous exposure 401 with private, no-store. OpenAPI lists bearer security for both operations. Alembic detected no drift and counts and fingerprints matched on all 13 previously checked operational tables. Only isolated test workspaces received fixtures.
- All 22 Chromium inventory and four targeted WebKit tests passed. The initial panel test matched two identical values. Scoping the assertion to the day-28 term resolved it. Both browsers exercised keyboard interaction at 320px, combined comparison, reset, table access and dialog overflow. The signed test provider checks origin, workspace override rejection and logout. Hosted owner and manual screen-reader checks remain pending.
- Passed 45 production frontend, 54 local-provider and 45 selected ML contract tests. Strict TypeScript, build and Git whitespace checks passed. ESLint reported only the existing TanStack React Compiler warning. No new dependencies or sealed holdout access.

### Phase 9.5 verification

- Passed 151 PostgreSQL backend tests and 45 selected ML contract cases. The local API-only rebuild returned readiness 200, OpenAPI bearer protection on both coverage operations and anonymous exposure 401 with private, no-store. Alembic was at `0007_replenishment_policy` before and after, with no drift. Read-only row counts and aggregate fingerprints matched across 14 operational tables including policies. No customer fixtures, new migration or dependency.
- Passed strict TypeScript, production build, 45 production frontend and 54 local-provider tests. ESLint had only the existing TanStack compiler compatibility warning. The inventory integration suite passed 26/26 on each of Chromium and WebKit. After adding the mobile policy and refresh case, all five replenishment cases passed in each browser, including four already in the full run. This gives 27 distinct inventory cases per browser, 349 passing cases across suites when counting browsers separately.
- Synthetic example with 76 recorded units, 24 confirmed incoming, 17/2 forecast units per day and a 15-unit buffer produced a gap of 17/2, an MOQ increment of 21/2 and five multiple-rounding units, giving a 24-unit suggestion. First-day SVG tooltip and table matched 135/2. Day 28 was −138. Combining +20%, a five-day delivery delay and a hypothetical 24-unit order gave −808/5. Another fixture ended exactly at zero without a deficit. Tests verify one, two and four displayed series (28, 56 and 112 table rows), policy conflicts, changed supply, strict reservations, supplier deactivation, overdue orders, cross-product stale reads, 403/409/413/422, network failure and expired sessions. The simulation-only interval left the baseline response unchanged and emitted no purchasing writes.
- Inspected ten isolated PNGs in the ignored `test-results/phase95/` folder, covering desktop and phone in both themes, policy, readiness, recommendation, baseline, negative coverage and comparison. Checked 320, 390, 768, 1024 and 1440 CSS pixels, system theme, reduced motion, keyboard actions, dialog Escape and focus restoration. Narrow breadcrumbs now truncate before the controls. Sticky date and case columns keep a readable minimum width. Regression checks cover both defects. Manual screen-reader and real hosted account acceptance are pending.

#### Local timings and bundle

Focused TestClient medians on PostgreSQL 17, 20 iterations per row, same workload as Phase 9.4. Each request still used six statements. The response grew by 78 bytes on this fixture. These small samples do not establish a statistically significant latency change.

| Lines | Alternatives | 9.4 HTTP ms | 9.5 HTTP ms | Projection µs | Bytes | Peak RSS MiB |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 4.518 | 4.709 | 110.4 | 12,804 | 118.29 |
| 1 | 1 | 4.789 | 4.892 | 109.6 | 22,781 | 118.54 |
| 1 | 3 | 4.944 | 5.178 | 108.8 | 42,399 | 118.91 |
| 50 | 0 | 5.723 | 5.978 | 117.4 | 28,860 | 119.16 |
| 50 | 1 | 5.967 | 6.242 | 119.6 | 38,865 | 119.16 |
| 50 | 3 | 6.840 | 6.538 | 118.0 | 58,574 | 119.54 |

Single local development-server samples in the full browser runs, including Playwright waiting and input. The entry measure starts at the palette trigger and ends at an enabled picker. Chart timing runs from the post-approval exposure response until SVG visibility. The 320px interaction removes C and reruns two alternatives until 56 rows render. These are neither production nor physical-device measurements.

| Browser | Entry ms | Select to policy ms | Chart ms | Three-case POST action to response ms | Response to comparison ms | Mobile ms |
|---|---:|---:|---:|---:|---:|---:|
| Chromium | 982 | 86 | 104 | 66 | 29 | 105 |
| WebKit | 1030 | 88 | 127 | 58 | 19 | 107 |

One product list request and six planning requests covered selection, approval, two comparisons and reset (three exposure GETs, one policy PUT and two simulation POSTs). Draft changes and switching chart series need no server round trip. One chart SVG remained after reset. Chromium used heap snapshots were 31.53 and 30.27 MiB before the first comparison and after reset in the full run. The capture run measured 25.92 and 37.05 MiB. Garbage collection and screenshot overhead vary. These samples cannot rule out leaks over a long session.

Gzipped production page entry chunks in KiB, summed individually using Node zlib. Replenishment adds a separate 66.05 KiB route. Overview changed from 59.81 to 59.73, Inventory from 105.61 to 105.44, Forecasts from 57.81 to 57.75 and login from 12.71 to 12.73. The shared SVG engine and tooltip import maps to 218.56 KiB gzipped across three deferred chunks, loaded only when the chart mounts and subject to cache reuse. Entry sizes exclude shared framework runtime and deferred imports. Reproduce after the production build from the repository root.

```bash
(cd frontend && node - <<'JS'
const fs=require('fs'), z=require('zlib')
for(const path of ['dashboard','dashboard/inventory','dashboard/forecasts','dashboard/replenishment','login']){
 const file='./.next/server/app/'+path+'/page_client-reference-manifest.js'
 if(!fs.existsSync(file)) continue
 require(file)
 const a=globalThis.__RSC_MANIFEST['/'+path+'/page'].entryJSFiles['[project]/app/'+path+'/page']
 console.log(path,a.length, (a.reduce((sum,c)=>sum+z.gzipSync(fs.readFileSync('.next/'+c)).length,0)/1024).toFixed(2))
}
const chunks = fs.readdirSync('.next/static/chunks').filter(f=>f.endsWith('.js'))
  .map(f=>fs.readFileSync('.next/static/chunks/'+f,'utf8'))
const match = chunks.map(s=>s.match(/\.A\(\d+\):\w+\.A\((\d+)\)\)\.then\(\(\{init:/)).find(Boolean)
if(match) {
  const entry = chunks.map(s=>s.split(','+match[1]+',a=>{a.v(b=>Promise.all(')[1]).find(Boolean)
  if(entry) {
    const paths = JSON.parse(entry.split('.map(')[0])
    console.log('deferred engine', paths.length, (paths.reduce((sum,c)=>sum+z.gzipSync(fs.readFileSync('.next/'+c)).length,0)/1024).toFixed(2))
  }
}
JS
)
```

The deferred lookup depends on this build's Turbopack output. If the pattern changes, inspect the `engine` import in the compiled EChart wrapper and sum its chunk list.

### Phase 9.5 acceptance follow-up

Confirm owner authorization and read-only evidence in a hosted account, and check chart summaries, validation errors and dialog focus with a screen reader. Use a designated test workspace for any write acceptance. Confirm real delivery timing and post-deficit business rules before interpreting conditional dates operationally. Simulation remains unsaved and purchasing remains manual.

## Phase 9.6 integration audit

The existing tests covered the critical boundaries. No formula or implementation change was warranted. Verified prior completed UTC sales days, exact MA(28) arithmetic, known zero versus unknown balance, calendar lead time, policy revision races, minimum then multiple rounding, receipt reconciliation and cancellation. The simulation and baseline use the same 28 dates, exclude later deliveries and preserve exact fractions. Interleaved writes did not change the active read snapshot.

The protected API resolved ownership from verified ES256 subjects. Tests covered expired and missing sessions, cross-workspace product and supplier rejection, same-origin writes, invalid fields, stale revisions, the 8 KiB simulation cap and private no-store responses (401, 403, 404, 409, 413 and 422 as applicable). Simulations remained read-only. Ordering and customer LightGBM inference are outside this path. A targeted scan of changed files and production browser chunks found no matching local private value, signed JWT, private key or Supabase secret-key pattern. This was a scoped check, not a Git history audit.

Read-only checks of the normal database matched the Phase 9.5 counts and aggregate fingerprints on 14 tables. Head remained `0007_replenishment_policy`, with no Alembic drift, unvalidated public constraints or invalid indexes. Readiness returned 200. All write tests used disposable PostgreSQL instances.

### Phase 9.6 measurements

The backend suite recorded these local TestClient medians over 20 requests per case. Phase 9.5 used a focused run. Comparisons include normal system and test-run variation.

| Open lines | Recommendation ms | Exposure ms (9.5 → 9.6) | Three alternatives ms (9.5 → 9.6) |
|---:|---:|---:|---:|
| 1 | 4.594 | 4.709 → 4.558 | 5.178 → 5.288 |
| 50 | 7.032 | 5.978 → 6.019 | 6.538 → 6.464 |

Each case used six SQL statements. Phase 9.5 did not record a separate recommendation benchmark. Production page entries were unchanged, including 66.05 KiB gzip for replenishment and 218.56 KiB for the shared deferred engine. In the focused browser run, Chromium and WebKit respectively took 84/87 ms from selection to policy access, 87/107 ms from exposure response to visible SVG and 70/57 ms from comparison action to response. The earlier comparison timings were 66/58 ms. One product list and six planning calls covered selection through reset. Chart options update in place and the test found one SVG after reset. The check does not measure long-session leaks.

### Closure and handoff

All 349 cases passed locally. The [verification commands](#verification-and-reproduction) covered 151 PostgreSQL, 45 ML contract, 45 production frontend and 54 local-provider cases. Each browser passed five focused replenishment tests followed by the other 22 inventory tests. Build, strict typing and whitespace checks passed. ESLint retained the existing TanStack compiler warning. No new defect was confirmed.

Phase 9 is closed locally. Hosted owner and manual screen-reader verification remain pending. Phases 10/11 should preserve the approval boundary and resolve intraday delivery timing and post-deficit treatment with the owner before using projections operationally.
