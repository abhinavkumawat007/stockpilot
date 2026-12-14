# Inventory catalog API

Phase 5.2 exposes the catalog under `/api/v1`. The protected dashboard and landing page keep their existing behavior. Interactive inventory management will use these endpoints in a later phase.

## Authentication and workspace scope

Send `Authorization: Bearer <Supabase access token>`. The existing verifier checks the signature, expiry, configured issuer and audience, and returns the UUID subject. Workspace resolution derives ownership from that verified subject. The API accepts no workspace or owner override. The first authenticated catalog request can create the caller's workspace, including a call to `GET /workspace`. Subsequent requests reuse it.

Concurrent provisioning uses the unique owner constraint and PostgreSQL's `INSERT … ON CONFLICT DO NOTHING`. If another transaction inserts first, a second statement at the default Read Committed isolation level reads the committed workspace. Category and product lookups always use the resolved workspace. A foreign ID and a nonexistent ID yield the same response, including when assigning a category to a product. [PostgreSQL Read Committed isolation](https://www.postgresql.org/docs/17/transaction-iso.html#XACT-READ-COMMITTED)

Catalog responses are private and successful responses carry `Cache-Control: no-store`. The public health and readiness routes retain their existing contracts. Configure the API with the intended Supabase project and keep bearer tokens out of URLs and logs. The CORS origin allowlist applies to catalog requests.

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
| POST | `/products/{product_id}/archive` | 200 | Set `is_active` to false and retain inventory history. |
| POST | `/products/{product_id}/restore` | 200 | Set `is_active` to true. |

Archive and restore return the product and are idempotent. SKU uniqueness includes archived products, so an archived SKU remains reserved. No product deletion endpoint is available.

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

Responses use `{"detail": "…"}`. They omit submitted values, database errors and credentials.

| Code | Meaning |
| --- | --- |
| 401 | Missing, expired or invalid bearer token. Includes `WWW-Authenticate: Bearer`. |
| 404 | Product or category missing from the caller's workspace. |
| 409 | Duplicate workspace-scoped name or SKU, category in use, or base-unit change after stock exists. |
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

Use the verified session access token with the existing API client. Its current helper handles GET requests. Extend the shared client for authenticated JSON mutations when wiring the frontend. Map table search, sort and pagination to the query parameters, and use `total` for server-side page counts. Render missing stock and missing thresholds separately from zero. Keep decimal costs as strings through editing and display. Refresh affected category and product queries after successful mutations. Show conflict and validation feedback without copying server logs into the interface.

A future movement posting operation needs workspace authorization and a transaction that locks the product and balance, validates base units and writes the ledger and projection together. This phase supplies catalog metadata and read-only balances. [Inventory database design](INVENTORY_DATABASE.md)
