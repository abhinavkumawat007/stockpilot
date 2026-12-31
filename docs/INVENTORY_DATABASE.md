# Inventory database and stock ledger

Alembic revision `0002_inventory` creates the workspace and inventory tables in PostgreSQL 17. Revision `0003_stock_posting` extends the ledger for transactional posting and preserves existing rows.

## Relationships

```mermaid
erDiagram
    WORKSPACES ||--o{ CATEGORIES : owns
    CATEGORIES ||--o{ PRODUCTS : classifies
    PRODUCTS ||--o| INVENTORY_BALANCES : has
    PRODUCTS ||--o{ STOCK_MOVEMENTS : records
    WORKSPACES o|--o{ STOCK_MOVEMENTS : attributes_actor

    WORKSPACES {
        uuid id PK
        uuid owner_subject UK
        timestamptz created_at
    }
    CATEGORIES {
        uuid id PK
        uuid workspace_id FK
        varchar name
        text description
        timestamptz created_at
        timestamptz updated_at
    }
    PRODUCTS {
        uuid id PK
        uuid workspace_id FK
        uuid category_id FK
        varchar sku
        varchar name
        text description
        varchar base_unit
        numeric unit_cost
        varchar currency
        bigint reorder_threshold
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    INVENTORY_BALANCES {
        uuid workspace_id PK, FK
        uuid product_id PK, FK
        bigint on_hand
        timestamptz updated_at
    }
    STOCK_MOVEMENTS {
        uuid id PK
        uuid workspace_id FK
        uuid product_id FK
        varchar movement_type
        bigint quantity_delta
        varchar transaction_reference
        text reason
        timestamptz occurred_at
        timestamptz created_at
        uuid actor_subject FK
        uuid idempotency_key
        varchar request_hash
        bigint on_hand_after
    }
```

The category relationship uses `(workspace_id, category_id)`. Balance and movement relationships use `(workspace_id, product_id)`. A populated actor pair matches the workspace ID and owner subject. These are composite foreign keys that check both values together. [PostgreSQL foreign-key constraints](https://www.postgresql.org/docs/17/ddl-constraints.html#DDL-CONSTRAINTS-FK)

| Table | Contract |
| --- | --- |
| `workspaces` | Database-generated UUID and one unique owner subject per workspace. A Supabase subject can own at most one workspace in this phase. No account passwords or credentials are stored. |
| `categories` | Workspace, name up to 120 characters and optional description. Names must be nonblank and unique within the workspace on `lower(btrim(name))`. |
| `products` | Category in the same workspace, SKU up to 80 characters, name up to 160 characters, optional description and base unit label up to 32 characters. Labels must be nonblank. SKU uniqueness uses `lower(btrim(sku))` within the workspace, including archived products. Active status defaults to true. Unit cost and currency are an optional pair. Reorder threshold may be null. |
| `inventory_balances` | Composite primary key permits one balance per product in its workspace. The initial model has one location per workspace. On-hand quantity is required on a balance row. A missing row means unknown, while an explicit zero means confirmed out of stock. |
| `stock_movements` | Database-generated UUID, product in the same workspace, signed delta, occurrence and creation times, optional reference and reason. Rows posted by the API have a verified actor, workspace-scoped idempotency key, request fingerprint and recorded stock after posting. Older rows can lack those posting fields. References are informational and may recur across lines. |

Normalization trims leading and trailing ASCII spaces and uses PostgreSQL's lowercase mapping under the database collation. Stored values retain their spelling. Internal whitespace and Unicode normalization forms are preserved. Catalog writes trim surrounding ASCII spaces and enforce the database uniqueness rules.

## Quantities, costs and dates

- Quantities are whole base units stored as `BIGINT`, with magnitude bounded by 9,007,199,254,740,991 for compatibility with dashboard safe integers. On-hand balances and known reorder thresholds are nonnegative. Validate integer input before SQL casts. Fractional physical inventory would need an explicit unit and precision contract across the database, API and dashboard.
- A receipt has a positive delta, a shipment has a negative delta, and an adjustment has a positive or negative nonzero delta. An explicit `opened` event records a counted quantity greater than or equal to zero. A partial unique index permits one opening per product. Opening and adjustment posts require a trimmed reason of at least eight characters.
- Unit cost is a nonnegative `NUMERIC(18,4)` with four fractional digits, represented by Python `Decimal`. Cost and currency must both be present or both absent. The database rejects `NaN` and requires three uppercase ASCII letters for currency. A future API should validate supported currency codes and reject excess scale before database coercion. Return decimal costs as strings and avoid summing costs across currencies without conversion. [PostgreSQL exact numeric types and scale](https://www.postgresql.org/docs/17/datatype-numeric.html#DATATYPE-NUMERIC-DECIMAL)
- Creation and update timestamps use `TIMESTAMPTZ`. Update triggers advance category, product and balance timestamps on row edits. A new movement's `created_at` uses the database clock after locking. The API accepts an earlier `occurred_at` with an explicit offset and defaults it to posting time. Responses serialize both to UTC.

## Authorization, indexing and deletion

The catalog routes use the existing verified Supabase JWT subject, resolve it to the authorized workspace, and include its scope in every lookup and write. The API must set the actor from verified identity. A supplied workspace ID, product ID, or user ID does not establish authority. Phase 5.2 adds workspace provisioning and [product and category endpoints](INVENTORY_API.md). Composite foreign keys enforce relationship integrity, while access control and least-privilege runtime roles are still required. This schema does not install PostgreSQL row-level policies.

Normalized category name and SKU indexes support workspace-scoped exact lookups. Products also have workspace/category and workspace/name/ID indexes for filtering and ordered lists. Stock movement indexes cover workspace history and workspace/product history ordered by occurrence time and UUID as a stable tie-breaker. The balance primary key supports the workspace/product lookup.

Foreign keys restrict deletion of referenced rows. Archive products with `is_active = false` and retain their balance and movement history. Categories in use and workspaces with inventory cannot be deleted through a cascade. Stock posting is append-only. Owner-confirmed product removal is the exception described below. Future runtime permissions should prevent direct movement updates and deletes, and corrections should use compensating entries. Privileged maintenance and migration downgrades can still remove rows.

Revision `0008_product_deletions` adds an initially empty, immutable marker keyed by workspace and product, with a timestamp and a composite owner foreign key. Downgrade refuses to discard markers. Do not run older API versions once markers exist.

A single Read Committed transaction locks the owner-scoped product for update and verifies the exact SKU. The lock serializes product writes and conflicts with foreign-key key-share locks. The service removes supplier associations and the current balance, even zero. It removes stock movements unless a receipt references the ledger, in which case the entire ledger remains for reconciliation. A database failure rolls back the transaction. No foreign key cascades or triggers are bypassed.

Sales revisions, original imports and approved planning revisions are immutable. Any sales observation, policy revision or purchase-order item (even a draft) preserves the original product as an inactive snapshot with a deletion marker. Shared suppliers, other products, orders and receipts stay intact. Catalog queries exclude markers even under archived/all filters. Operational sales, stock, forecast and planning access excludes these products. Historical order detail still resolves its original SKU. A deleted line cannot receive further deliveries. Other lines can still be received separately. Resolve open commitments before deleting. Without protected references the service physically deletes the product. Verify any additional retention rules before enabling this workflow in a new jurisdiction.

## Ledger and reconciliation

Stock movements are the durable record. The balance row is the projection for current stock. An opening post requires an active product with neither a balance row nor earlier movements. Zero creates both a balance row and a zero opening event. Ordinary receipts, shipments and adjustments require a known balance. Archived products can be read and their history remains available.

Posting runs in one Read Committed transaction. In lock order, the service resolves the verified actor's workspace, acquires a transaction advisory lock for the workspace and idempotency key, then locks the product row with `FOR UPDATE` before reading or locking the balance. Archive, restore and catalog base-unit changes also lock the product row. The product lock protects the absent-balance case during initialization. Posting validates the resulting balance before committing the projection and ledger row together. Any failure rolls back both. [PostgreSQL explicit locking](https://www.postgresql.org/docs/17/explicit-locking.html)

The ledger enforces unique posting keys per workspace. An identical retry returns the original movement and its original balance snapshot, even after subsequent changes or archival. A different request using the same key returns a conflict. The key and normalized request fingerprint are written with the ledger, so a failed transaction leaves the key available for retry. Transaction references remain free-form audit context.

For products with an opening event, reconcile current stock against the sum of every committed delta, including the opening. Flag missing projections and any mismatch. For older rows without a known opening, record that the baseline is unverified. Review supporting counts or source documents before reconciling. The API rejects an opening when earlier ledger rows exist without a balance. A discrepancy in physical stock calls for an authorized compensating adjustment with a reason. A projection defect calls for controlled reconciliation against the ledger. Review legacy records under authorized maintenance access.

The list orders by occurrence time and UUID. The projection changes in posting order. Backdated records can therefore appear before entries that were committed earlier. `on_hand_after` describes the posting result and does not represent a reconstructed balance at the occurrence timestamp.

## Migration and tests

For local Compose, verify the PostgreSQL connection before applying schema changes. The API startup command applies pending revisions. If the API container is already running an older image, use an updated image for the migration command.

```bash
docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U stockpilot -d stockpilot -c 'SELECT 1'
docker compose build api
docker compose run --rm --no-deps api alembic upgrade head
docker compose run --rm --no-deps api alembic current
docker compose run --rm --no-deps api alembic check
```

Revision `0002_inventory` adds objects without rewriting existing tables. Its downgrade removes the new inventory tables. Run downgrades only on disposable databases. Do not run this downgrade on a database with live inventory history.

Revision `0003_stock_posting` allows the original rows to keep null posting metadata. Its downgrade refuses to run once there are Phase 5.4 postings because the previous revision cannot represent the full audit trail. Use a forward migration if the ledger already contains those posts.

The PostgreSQL tests require `INVENTORY_TEST_DATABASE_URL` pointing to a loopback, disposable database named `stockpilot_test` at the empty schema or baseline revision. Migration tests roll back their changes. Concurrency tests create isolated schemas with real commits and clean up those schemas. The integration tests exercise the Alembic migrations. CI supplies the opt-in test URL using its isolated PostgreSQL service.

## Dashboard mapping

| Panel or KPI | Inventory and analytics inputs |
| --- | --- |
| Products | Count active workspace products. |
| Stock on hand | Sum established scoped balances by exact base unit, with unknown balances reported separately. |
| Low stock and inventory health | Compare positive stock with a known threshold. Zero stock is out of stock. Positive stock without a threshold and missing balances are unknown. |
| Recent Inventory Activity | Read workspace movements newest first, with the product ID and display metadata. |
| Open orders | Count issued or partially received orders with outstanding quantities. |
| Demand Intelligence, Stockout Risk and Replenishment Insights | Require dated sales, availability, supplier or validated model inputs. A shipment movement alone does not establish a sale. |

## Supplier and purchasing records

Revision `0004_purchasing` adds suppliers, supplier-product terms, purchase orders and their lines, and purchase receipts and their lines. Workspace-scoped foreign keys constrain supplier and product references. A receipt line also references an item on the same order and a stock movement for the same workspace and product. Reference constraints restrict deletion. The migration preserves prior stock rows and its downgrade refuses when procurement records exist.

A product can have multiple suppliers or no supplier. Supplier terms are keyed by workspace, supplier and product, and may include a vendor reference, lead time in whole days, a minimum order quantity and a cost/currency pair. A null lead time means unknown. Submission checks the current supplier minimum for each configured product. Products without supplier terms have a one-unit minimum. Costs in supplier terms are optional and an order stores the agreed cost and base unit on each line. Updating terms leaves existing draft and submitted line costs intact. A product with order lines cannot change its base unit.

Purchase order references are unique within the workspace after trimming ASCII spaces and applying the database's lowercase comparison. Each order has one currency. Order and line amounts use exact decimal arithmetic and are serialized as strings. The displayed original order total includes the original ordered quantities. It remains an audit amount after cancellation. Taxes, freight allocation, multi-currency totals, conversions and pack-size rounding are outside this phase.

### State transitions

| Current state | Operation | Next state and result |
| --- | --- | --- |
| Draft | Edit | Draft with updated order lines and terms. |
| Draft | Submit | Ordered. Supplier and products must be active and configured minimum quantities must be met. Stock stays as recorded before submission. |
| Ordered or partially received | Receive | Partially received when units remain, or received when every line is complete. |
| Draft, ordered or partially received | Cancel | Cancelled. Each line records its ordered quantity less its received quantity as cancelled. Earlier receipts and their movements remain in the ledger. |
| Received or cancelled | Read | Final state. |

Outstanding units equal ordered minus received minus cancelled, computed per line. Existing issued orders can receive from an archived supplier. An archived product must be restored before its quantities can be received. Any outstanding units can be cancelled instead. Receipt posting requires an existing balance for every delivered product. Record a counted opening quantity, including confirmed zero, through Inventory first.

### Receipt transaction

Acquire the workspace/key transaction lock before the order row. Lock the order and its items, validate outstanding quantities, then lock the delivered product rows in ascending UUID order. The stock service takes balance locks under those product locks. Ordinary stock posting acquires its own key lock before locking one product, and archival locks the product. Supplier and order editing lock supplier rows before products when supplier state matters. [PostgreSQL explicit locking](https://www.postgresql.org/docs/17/explicit-locking.html)

Validate and post the entire delivery inside one transaction. The shared stock service appends a `received` movement and updates the balance for each delivered line. That transaction also inserts the receipt and receipt lines, links every stock movement, increments received units and records the resulting order status. A failure on any line rolls back them all. A workspace-scoped idempotency key and normalized fingerprint return the original receipt for identical retries, including after an order closes. Different use of the same key returns a conflict. Receipt lines can be reconciled against movement deltas, order item received quantities and on-hand stock. Future lead-time analysis can compare recorded delivery timestamps with order and expected-delivery dates while retaining supplier terms as separate inputs.

## Phase 5.7 integrity audit

Real PostgreSQL regression tests exercised fresh installation, historical migration preservation, rejected destructive downgrades, cross-workspace foreign keys, exact decimal values, opening counts, concurrent stock posts and duplicate receipt keys. Additional direct constraint tests attempted mismatched supplier-product, order-actor, order-product, receipt-actor, receipt-order-line and receipt-movement references. PostgreSQL rejected each attempted mismatch. A forced unexpected failure immediately before commit rolled back the catalog write and returned a redacted error. Existing transaction tests also verify multi-line delivery rollback when a later line cannot post.

Order detail now uses one statement snapshot for its header, exact decimal total and lines. The total is computed once in a materialized header CTE before joining the bounded line set. Existing transactional locking and immutable receipt/ledger contracts remain in effect. Revision `0004_purchasing` remains head, and `alembic check` reported no model drift. Phase 5.7 only specifies Alembic's platform path separator to remove its legacy configuration diagnostic. No new schema revision or indexes were required.

The normal development database retained its existing volume. A repeatable-read, read-only comparison of row counts and content digests across all 11 business tables matched before and after the API rebuild. No test business records were inserted there.

### Data science handoff

The current ledger provides inventory changes, a verified opening baseline for newly posted products, recorded on-hand balances and purchase commitments. Historical analysis should use occurrence and posting timestamps for their respective purposes. Legacy movements without a recorded opening cannot establish a complete balance history. Current threshold and catalog status do not reconstruct past threshold or status changes.

Future sales observations should use a separate workspace-scoped dataset identity with stable external product and location identifiers, an explicit mapping to the internal product UUID, a reporting date, defined units, and observation provenance. An absent balance, absent sales observation and observed zero each have separate meanings. External datasets cannot supply stock counts, supplier terms or purchase receipts without independently verified records. See the [data science integration boundaries](ARCHITECTURE.md#data-science-handoff) for the planned mapping and forecasting contracts.

## Phase 8.1 daily customer-sales observations

Revision `0005_daily_sales` adds a separate and initially empty daily-sales observation revision history. Stock movements and purchase records retain their original semantics. The table records workspace/product/date/revision identity, a base-unit snapshot, UTC dates, exact quantities, coverage state, verification/source reference and idempotency metadata. A composite predecessor reference and immutable row trigger preserve revision history. The latest revision is canonical even when it records incomplete coverage. Downgrade is permitted only while the new table is empty. The existing product base-unit guard also protects sales history.

The complete schema, read-only readiness query, correction policy and normal-local migration preservation results are documented in [Forecasting foundation](FORECASTING.md). No verified sales ingestion or backfill has been performed.

## Phase 8.2 sales ingestion

Revision `0006_sales_ingestion` adds nullable recording, attestation and CSV linkage fields to daily-sales revisions, and immutable `sales_imports` records with actor/workspace ownership, bounded original CSV, SHA-256, request hash, timestamp and accepted row counts. Composite foreign keys protect recorders and import references; the workspace/import/row unique constraint prevents duplicate batch linkage. Original rows and audit fields are preserved. Downgrade requires both the new batch table and the Phase 8.2 ingestion history to be empty. An import locks product rows in ascending UUID order and rechecks canonical history before writing a batch and all new observations in a single transaction. The existing product/date/revision primary key and immutable sales rows continue to protect correction history. See [Forecasting](FORECASTING.md#additive-migration-and-handoff).

## Phase 8.6 verification

Alembic remained at `0006_sales_ingestion` with no drift. No new index or migration was needed. The owner-scoped forecast SELECT already retrieves the latest revisions. Serializing them for the dashboard requires no additional SQL. In a PostgreSQL test, a correction committed on a separate connection after SELECT and before application consumption. The pending response retained the old quantity and revision. A subsequent query saw the correction. The assertion covers one statement snapshot under PostgreSQL READ COMMITTED. Separate HTTP reads do not share a transaction.

## Phase 9.1 planning reads

No migration. A request-scoped REPEATABLE READ, READ ONLY transaction combines owner-scoped product and optional balance, effective daily sales, open purchase lines with grouped receipts, and supplier-product terms. The first SELECT establishes the snapshot. A concurrent receipt regression verifies that stock and inbound stay on the same side of a committed delivery. See [read limits and consistency](REPLENISHMENT.md#consistency-and-limits).

## Phase 9.2 policy approvals

`0007_replenishment_policy` follows `0006_sales_ingestion`. It adds an initially empty `replenishment_policies` table. The primary key (workspace_id, product_id, revision) supports a backward scan for the newest revision. No secondary index was added. Composite restrictive foreign keys bind the product, supplier and approving owner to the workspace. Checks constrain the revision, unit, day ranges, quantities and modes. A trigger rejects updates and deletes. Approval time uses the database clock with time zone.

The mutable supplier-product association can still be removed. The approval keeps its supplier, unit, terms timestamp, duration and minimum as audit evidence. The service checks the live association on approval and again on assessment. A superseding approval is a new row. Downgrade takes an exclusive lock and refuses to drop populated history. Use a forward migration once approvals exist. Empty downgrade, re-upgrade, preservation and populated refusal were exercised only on disposable PostgreSQL 17.

## Phase 9.3 recommendation snapshot

No migration or index change. At `0007_replenishment_policy` the recommendation reuses the five planning reads and transaction setup. No persisted recommendation, order, movement or reservation is created. A regression commits a partial receipt, sales correction, cancellation, revised approval and supplier archive separately after the first SELECT. In each case the pending response matches the full pre-commit response and the next request observes the change.

## Phase 9.4 read-only scenarios

Head remains `0007_replenishment_policy`. Both exposure operations use one REPEATABLE READ, READ ONLY transaction. The query count stays at five reads plus transaction setup for one to three comparisons. There are no new indexes or tables. The fixture verifies identical pre-commit responses while a second connection commits a receipt, effective sales correction, cancellation, new policy or supplier deactivation. Each succeeding call reflects the committed state. Delaying a selected delivery moves only the simulated remaining quantity for this product. No purchasing, movement, reservation or policy write is performed.
