"""Add opening stock and durable movement posting metadata."""

import sqlalchemy as sa
from alembic import op

revision = "0003_stock_posting"
down_revision = "0002_inventory"
branch_labels = None
depends_on = None

table = "stock_movements"
quantity_rules = (
    "quantity_delta BETWEEN -9007199254740991 AND 9007199254740991 AND "
    "((movement_type = 'received' AND quantity_delta > 0) OR "
    "(movement_type = 'shipped' AND quantity_delta < 0) OR "
    "(movement_type = 'adjusted' AND quantity_delta <> 0)"
)


def upgrade() -> None:
    op.add_column(table, sa.Column("idempotency_key", sa.Uuid()))
    op.add_column(table, sa.Column("request_hash", sa.String(64)))
    op.add_column(table, sa.Column("on_hand_after", sa.BigInteger()))
    op.drop_constraint("ck_stock_movements_type_quantity", table, type_="check")
    op.create_check_constraint(
        "ck_stock_movements_type_quantity", table,
        quantity_rules + " OR (movement_type = 'opened' AND quantity_delta >= 0))",
    )
    op.create_unique_constraint("uq_stock_movements_workspace_key", table, ["workspace_id", "idempotency_key"])
    op.create_check_constraint(
        "ck_stock_movements_posting", table,
        "(idempotency_key IS NULL AND request_hash IS NULL AND on_hand_after IS NULL AND movement_type <> 'opened') "
        "OR (idempotency_key IS NOT NULL AND request_hash IS NOT NULL AND actor_subject IS NOT NULL "
        "AND on_hand_after IS NOT NULL AND on_hand_after BETWEEN 0 AND 9007199254740991 "
        "AND (movement_type NOT IN ('opened', 'adjusted') OR (reason IS NOT NULL AND length(btrim(reason)) >= 8)) "
        "AND (movement_type <> 'opened' OR on_hand_after = quantity_delta))",
    )
    op.create_index(
        "uq_stock_movements_opening", table, ["workspace_id", "product_id"],
        unique=True, postgresql_where=sa.text("movement_type = 'opened'"),
    )


def downgrade() -> None:
    # The previous schema cannot retain a posted event's complete audit record.
    op.execute("LOCK TABLE stock_movements IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM stock_movements WHERE idempotency_key IS NOT NULL)")):
        raise RuntimeError("Stock posting history exists. Preserve it and use a forward migration.")
    op.drop_index("uq_stock_movements_opening", table_name=table)
    op.drop_constraint("ck_stock_movements_posting", table, type_="check")
    op.drop_constraint("uq_stock_movements_workspace_key", table, type_="unique")
    op.drop_constraint("ck_stock_movements_type_quantity", table, type_="check")
    op.create_check_constraint("ck_stock_movements_type_quantity", table, quantity_rules + ")")
    for column in ("on_hand_after", "request_hash", "idempotency_key"):
        op.drop_column(table, column)
