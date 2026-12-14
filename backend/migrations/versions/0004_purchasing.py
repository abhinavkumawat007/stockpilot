"""Add workspace-scoped suppliers, purchase orders and stock receipt audit records."""

from alembic import op
import sqlalchemy as sa

revision = "0004_purchasing"
down_revision = "0003_stock_posting"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'suppliers',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('workspace_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('contact_name', sa.String(length=160), nullable=True),
        sa.Column('email', sa.String(length=254), nullable=True),
        sa.Column('phone', sa.String(length=48), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("btrim(name) <> ''", name='ck_suppliers_name'),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], name='fk_suppliers_workspace', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('workspace_id', 'id', name='uq_suppliers_workspace_id')
    )
    op.create_index('uq_suppliers_workspace_name', 'suppliers', ['workspace_id', sa.literal_column('lower(btrim(name))')], unique=True)
    op.create_table(
        'purchase_orders',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('workspace_id', sa.Uuid(), nullable=False),
        sa.Column('supplier_id', sa.Uuid(), nullable=False),
        sa.Column('actor_subject', sa.Uuid(), nullable=False),
        sa.Column('reference', sa.String(length=120), nullable=False),
        sa.Column('status', sa.String(length=20), server_default=sa.text("'draft'"), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('order_date', sa.Date(), nullable=False),
        sa.Column('expected_delivery_date', sa.Date(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('submitted_by', sa.Uuid(), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_by', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("btrim(reference) <> ''", name='ck_purchase_orders_reference'),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name='ck_purchase_orders_currency'),
        sa.CheckConstraint("status IN ('draft','ordered','partially_received','received','cancelled') AND (submitted_at IS NULL) = (submitted_by IS NULL) AND (status NOT IN ('ordered','partially_received','received') OR submitted_at IS NOT NULL) AND (status = 'cancelled') = (cancelled_at IS NOT NULL) AND (cancelled_at IS NULL) = (cancelled_by IS NULL)", name='ck_purchase_orders_lifecycle'),
        sa.CheckConstraint('expected_delivery_date >= order_date', name='ck_purchase_orders_dates'),
        sa.ForeignKeyConstraint(['workspace_id', 'actor_subject'], ['workspaces.id', 'workspaces.owner_subject'], name='fk_purchase_orders_actor', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workspace_id', 'cancelled_by'], ['workspaces.id', 'workspaces.owner_subject'], name='fk_purchase_orders_cancel_actor', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workspace_id', 'submitted_by'], ['workspaces.id', 'workspaces.owner_subject'], name='fk_purchase_orders_submit_actor', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workspace_id', 'supplier_id'], ['suppliers.workspace_id', 'suppliers.id'], name='fk_purchase_orders_supplier', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('workspace_id', 'id', name='uq_purchase_orders_workspace_id')
    )
    op.create_index('ix_purchase_orders_status', 'purchase_orders', ['workspace_id', 'status', 'created_at', 'id'], unique=False)
    op.create_index('ix_purchase_orders_supplier', 'purchase_orders', ['workspace_id', 'supplier_id'], unique=False)
    op.create_index('uq_purchase_orders_reference', 'purchase_orders', ['workspace_id', sa.literal_column('lower(btrim(reference))')], unique=True)
    op.create_table(
        'purchase_order_items',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('workspace_id', sa.Uuid(), nullable=False),
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=False),
        sa.Column('base_unit', sa.String(length=32), nullable=False),
        sa.Column('ordered_quantity', sa.BigInteger(), nullable=False),
        sa.Column('received_quantity', sa.BigInteger(), server_default=sa.text('0'), nullable=False),
        sa.Column('cancelled_quantity', sa.BigInteger(), server_default=sa.text('0'), nullable=False),
        sa.Column('unit_cost', sa.Numeric(precision=18, scale=4), nullable=False),
        sa.CheckConstraint("unit_cost >= 0 AND unit_cost <> 'NaN'::numeric", name='ck_purchase_order_items_cost'),
        sa.CheckConstraint('ordered_quantity BETWEEN 1 AND 9007199254740991 AND received_quantity BETWEEN 0 AND ordered_quantity AND cancelled_quantity BETWEEN 0 AND ordered_quantity - received_quantity', name='ck_purchase_order_items_quantities'),
        sa.ForeignKeyConstraint(['workspace_id', 'order_id'], ['purchase_orders.workspace_id', 'purchase_orders.id'], name='fk_purchase_order_items_order', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workspace_id', 'product_id'], ['products.workspace_id', 'products.id'], name='fk_purchase_order_items_product', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('workspace_id', 'order_id', 'product_id', 'id', name='uq_purchase_order_items_identity'),
        sa.UniqueConstraint('workspace_id', 'order_id', 'product_id', name='uq_purchase_order_items_product')
    )
    op.create_index('ix_purchase_order_items_product', 'purchase_order_items', ['workspace_id', 'product_id'], unique=False)
    op.create_table(
        'purchase_receipts',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('workspace_id', sa.Uuid(), nullable=False),
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('actor_subject', sa.Uuid(), nullable=False),
        sa.Column('idempotency_key', sa.Uuid(), nullable=False),
        sa.Column('request_hash', sa.String(length=64), nullable=False),
        sa.Column('order_status_after', sa.String(length=20), nullable=False),
        sa.Column('reference', sa.String(length=120), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("order_status_after IN ('partially_received','received')", name='ck_purchase_receipts_status'),
        sa.ForeignKeyConstraint(['workspace_id', 'actor_subject'], ['workspaces.id', 'workspaces.owner_subject'], name='fk_purchase_receipts_actor', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workspace_id', 'order_id'], ['purchase_orders.workspace_id', 'purchase_orders.id'], name='fk_purchase_receipts_order', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('workspace_id', 'idempotency_key', name='uq_purchase_receipts_key'),
        sa.UniqueConstraint('workspace_id', 'order_id', 'id', name='uq_purchase_receipts_identity')
    )
    op.create_index('ix_purchase_receipts_order_time', 'purchase_receipts', ['workspace_id', 'order_id', sa.literal_column('created_at DESC'), sa.literal_column('id DESC')], unique=False)
    op.create_table(
        'supplier_products',
        sa.Column('workspace_id', sa.Uuid(), nullable=False),
        sa.Column('supplier_id', sa.Uuid(), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=False),
        sa.Column('supplier_reference', sa.String(length=120), nullable=True),
        sa.Column('lead_time_days', sa.Integer(), nullable=True),
        sa.Column('minimum_order_quantity', sa.BigInteger(), server_default=sa.text('1'), nullable=False),
        sa.Column('unit_cost', sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column('currency', sa.String(length=3), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(unit_cost IS NULL AND currency IS NULL) OR (unit_cost IS NOT NULL AND unit_cost >= 0 AND unit_cost <> 'NaN'::numeric AND currency IS NOT NULL AND currency ~ '^[A-Z]{3}$')", name='ck_supplier_products_cost_currency'),
        sa.CheckConstraint('lead_time_days BETWEEN 0 AND 3650', name='ck_supplier_products_lead_time'),
        sa.CheckConstraint('minimum_order_quantity BETWEEN 1 AND 9007199254740991', name='ck_supplier_products_moq'),
        sa.ForeignKeyConstraint(['workspace_id', 'product_id'], ['products.workspace_id', 'products.id'], name='fk_supplier_products_product', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workspace_id', 'supplier_id'], ['suppliers.workspace_id', 'suppliers.id'], name='fk_supplier_products_supplier', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('workspace_id', 'supplier_id', 'product_id')
    )
    op.create_index('ix_supplier_products_product', 'supplier_products', ['workspace_id', 'product_id'], unique=False)
    op.create_unique_constraint('uq_stock_movements_product_identity', 'stock_movements', ['workspace_id', 'product_id', 'id'])
    op.create_table(
        'purchase_receipt_items',
        sa.Column('receipt_id', sa.Uuid(), nullable=False),
        sa.Column('order_item_id', sa.Uuid(), nullable=False),
        sa.Column('workspace_id', sa.Uuid(), nullable=False),
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=False),
        sa.Column('quantity', sa.BigInteger(), nullable=False),
        sa.Column('movement_id', sa.Uuid(), nullable=False),
        sa.CheckConstraint('quantity BETWEEN 1 AND 9007199254740991', name='ck_purchase_receipt_items_quantity'),
        sa.ForeignKeyConstraint(['workspace_id', 'order_id', 'product_id', 'order_item_id'], ['purchase_order_items.workspace_id', 'purchase_order_items.order_id', 'purchase_order_items.product_id', 'purchase_order_items.id'], name='fk_purchase_receipt_items_order_item', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workspace_id', 'order_id', 'receipt_id'], ['purchase_receipts.workspace_id', 'purchase_receipts.order_id', 'purchase_receipts.id'], name='fk_purchase_receipt_items_receipt', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workspace_id', 'product_id', 'movement_id'], ['stock_movements.workspace_id', 'stock_movements.product_id', 'stock_movements.id'], name='fk_purchase_receipt_items_movement', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('receipt_id', 'order_item_id'),
        sa.UniqueConstraint('movement_id', name='uq_purchase_receipt_items_movement')
    )

    for table in ("suppliers", "supplier_products", "purchase_orders"):
        op.execute(f"CREATE TRIGGER set_updated_at BEFORE UPDATE ON {table} "
                   "FOR EACH ROW EXECUTE FUNCTION inventory_set_updated_at()")


def downgrade() -> None:
    op.execute("LOCK TABLE suppliers, purchase_orders IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM suppliers)")):
        raise RuntimeError("Procurement data exists. Preserve it and use a forward migration.")
    op.drop_table("purchase_receipt_items")
    op.drop_constraint("uq_stock_movements_product_identity", "stock_movements", type_="unique")
    op.drop_index('ix_supplier_products_product', table_name='supplier_products')
    op.drop_table('supplier_products')
    op.drop_index('ix_purchase_receipts_order_time', table_name='purchase_receipts')
    op.drop_table('purchase_receipts')
    op.drop_index('ix_purchase_order_items_product', table_name='purchase_order_items')
    op.drop_table('purchase_order_items')
    op.drop_index('uq_purchase_orders_reference', table_name='purchase_orders')
    op.drop_index('ix_purchase_orders_supplier', table_name='purchase_orders')
    op.drop_index('ix_purchase_orders_status', table_name='purchase_orders')
    op.drop_table('purchase_orders')
    op.drop_index('uq_suppliers_workspace_name', table_name='suppliers')
    op.drop_table('suppliers')
