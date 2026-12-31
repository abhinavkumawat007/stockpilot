"""Keep a permanent owner-scoped marker for products with retained history."""
from alembic import op
import sqlalchemy as sa

revision = "0008_product_deletions"
down_revision = "0007_replenishment_policy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_deletions",
        sa.Column("workspace_id", sa.Uuid(), primary_key=True),
        sa.Column("product_id", sa.Uuid(), primary_key=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
        sa.ForeignKeyConstraint(["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
                                name="fk_deletion_product", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id", "deleted_by"], ["workspaces.id", "workspaces.owner_subject"],
                                name="fk_deletion_owner", ondelete="RESTRICT"),
    )
    op.execute("""
        CREATE FUNCTION prevent_deletion_reversal() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Product deletion is final.' USING ERRCODE = '23514';
        END; $$
    """)
    op.execute("CREATE TRIGGER deletion_immutable BEFORE UPDATE OR DELETE ON product_deletions "
               "FOR EACH ROW EXECUTE FUNCTION prevent_deletion_reversal()")


def downgrade() -> None:
    op.execute("LOCK TABLE product_deletions IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT FROM product_deletions)")):
        raise RuntimeError("Cannot discard product deletion history.")
    op.drop_table("product_deletions")
    op.execute("DROP FUNCTION prevent_deletion_reversal()")
