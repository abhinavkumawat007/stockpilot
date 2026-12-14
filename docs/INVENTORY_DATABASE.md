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

Foreign keys restrict deletion of referenced rows. Archive products with `is_active = false` and retain their balance and movement history. Categories in use and workspaces with inventory cannot be deleted through a cascade. Movement history is append-only at the service boundary. Future runtime permissions should prevent direct movement updates and deletes, and corrections should use compensating entries. Privileged maintenance and migration downgrades can still remove rows.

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

| Panel or KPI | Future inventory inputs |
| --- | --- |
| Products | Count active workspace products. |
| Stock on hand | Sum established scoped balances, with unknown balances reported separately. |
| Low stock and inventory health | Compare positive stock with a known threshold. Zero stock is out of stock. Positive stock without a threshold and missing balances are unknown. |
| Recent Inventory Activity | Read workspace movements newest first, with the product ID and display metadata. |
| Open orders, Demand Intelligence, Stockout Risk and Replenishment Insights | Require additional order, dated sales, supplier or validated model inputs. A shipment movement alone does not establish a sale. |
