from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.catalog import WorkspaceRead
from app.schemas.dashboard import Availability, DashboardOverview

# All aggregations and the bounded history read execute in the same statement snapshot.
# The active-stock CTE is reused by the coverage and unit-specific aggregates.
OVERVIEW_SQL = text("""
WITH active_stock AS (
    SELECT p.base_unit, b.on_hand,
           CASE
               WHEN b.on_hand IS NULL THEN 'unknown'
               WHEN b.on_hand = 0 THEN 'out'
               WHEN p.reorder_threshold IS NULL THEN 'unknown'
               WHEN b.on_hand <= p.reorder_threshold THEN 'low'
               ELSE 'healthy'
           END AS band
    FROM products p
    LEFT JOIN inventory_balances b
      ON b.workspace_id = p.workspace_id AND b.product_id = p.id
    WHERE p.workspace_id = :workspace_id AND p.is_active
), coverage AS (
    SELECT count(*) AS active_products, count(on_hand) AS known_balances,
           count(*) FILTER (WHERE band = 'healthy') AS healthy,
           count(*) FILTER (WHERE band = 'low') AS low,
           count(*) FILTER (WHERE band = 'out') AS out,
           count(*) FILTER (WHERE band = 'unknown') AS unknown
    FROM active_stock
), unit_totals AS (
    SELECT base_unit, count(*) AS products, count(on_hand) AS known_products,
           sum(on_hand)::text AS on_hand
    FROM active_stock
    GROUP BY base_unit
), recent AS (
    SELECT id, workspace_id, product_id, movement_type, quantity_delta,
           occurred_at, transaction_reference, reason
    FROM stock_movements m
    WHERE workspace_id = :workspace_id
      AND NOT EXISTS (SELECT FROM product_deletions d
                      WHERE d.workspace_id = m.workspace_id AND d.product_id = m.product_id)
    ORDER BY occurred_at DESC, id DESC
    LIMIT 5
), activity AS (
    SELECT m.id, m.product_id, p.name AS product_name, p.sku, p.base_unit,
           m.movement_type, m.quantity_delta, m.occurred_at,
           m.transaction_reference, m.reason,
           r.id AS purchase_receipt_id, r.reference AS purchase_receipt_reference,
           o.reference AS purchase_order_reference
    FROM recent m
    JOIN products p ON p.workspace_id = m.workspace_id AND p.id = m.product_id
    LEFT JOIN purchase_receipt_items ri
      ON ri.workspace_id = m.workspace_id AND ri.movement_id = m.id AND ri.product_id = m.product_id
    LEFT JOIN purchase_receipts r
      ON r.workspace_id = ri.workspace_id AND r.order_id = ri.order_id AND r.id = ri.receipt_id
    LEFT JOIN purchase_orders o ON o.workspace_id = r.workspace_id AND o.id = r.order_id
)
SELECT statement_timestamp() AS snapshot_at,
       coverage.*,
       -- Legacy product_deletions markers may still reference pre-existing open POs until cancelled.
       (SELECT count(*) FROM purchase_orders o
        WHERE o.workspace_id = :workspace_id AND o.status IN ('ordered', 'partially_received')
          AND EXISTS (
              SELECT 1 FROM purchase_order_items i
              WHERE i.workspace_id = o.workspace_id AND i.order_id = o.id
                AND i.ordered_quantity > i.received_quantity + i.cancelled_quantity
          )) AS open_orders,
       COALESCE((SELECT jsonb_agg(to_jsonb(u) ORDER BY u.base_unit) FROM unit_totals u), '[]'::jsonb)
           AS stock_by_unit,
       COALESCE((SELECT jsonb_agg(to_jsonb(a) ORDER BY a.occurred_at DESC, a.id DESC) FROM activity a), '[]'::jsonb)
           AS recent_movements
FROM coverage
""")


def coverage_availability(known: int, total: int) -> Availability:
    if known == total:
        return "ready"
    return "partial" if known else "unavailable"


def get_overview(db: Session, workspace: WorkspaceRead) -> DashboardOverview:
    row = db.execute(OVERVIEW_SQL, {"workspace_id": workspace.id}).mappings().one()
    total = row["active_products"]
    known = row["known_balances"]
    health = {band: row[band] for band in ("healthy", "low", "out", "unknown")}
    return DashboardOverview(
        workspace=workspace, snapshot_at=row["snapshot_at"],
        active_products=total, known_balances=known, missing_balances=total - known,
        stock_by_unit=row["stock_by_unit"], low_stock=health["low"], open_orders=row["open_orders"],
        health=health, recent_movements=row["recent_movements"],
        availability={
            "products": "ready", "stock": coverage_availability(known, total),
            "low_stock": coverage_availability(total - health["unknown"], total),
            "open_orders": "ready", "health": "ready", "recent_activity": "ready",
        },
    )
