"""Run against a disposable local stockpilot_test database with INVENTORY_TEST_DATABASE_URL."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Category, InventoryBalance, Product, StockMovement, Workspace


@pytest.fixture
def migration(postgres):
    backend = Path(__file__).resolve().parents[1]
    config = Config(str(backend / "alembic.ini"))
    config.set_main_option("script_location", str(backend / "migrations"))
    with postgres.connect() as connection:
        transaction = connection.begin()
        try:
            config.attributes["connection"] = connection
            yield connection, config
        finally:
            transaction.rollback()


@pytest.fixture
def session(migration):
    connection, config = migration
    command.upgrade(config, "head")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        yield db


def category_for(session, owner=None, name="Hardware"):
    category = Category(workspace=Workspace(owner_subject=owner or uuid4()), name=name)
    session.add(category)
    session.flush()
    return category


def product_for(session, category, sku="AB-1", **fields):
    product = Product(category=category, sku=sku, name="Bolt", base_unit="each", **fields)
    session.add(product)
    session.flush()
    return product


def movement_for(product, movement_type="received", delta=1, **fields):
    return StockMovement(
        workspace_id=product.workspace_id, product_id=product.id, movement_type=movement_type,
        quantity_delta=delta, occurred_at=datetime(2026, 12, 14, 14, tzinfo=timezone(timedelta(hours=5, minutes=30))),
        **fields,
    )


def assert_rejected(session, instance, constraint):
    with pytest.raises(IntegrityError) as error, session.begin_nested():
        session.add(instance)
        session.flush()
    assert error.value.orig.diag.constraint_name == constraint


def test_models_database_defaults_and_timestamps(session):
    category = category_for(session)
    product = product_for(session, category, unit_cost=Decimal("125.0017"), currency="USD", reorder_threshold=0)
    balance = InventoryBalance(product=product, on_hand=0)
    movement = movement_for(product, actor_subject=category.workspace.owner_subject)
    session.add_all([balance, movement])
    session.flush()
    session.expire_all()

    assert product.category.workspace == category.workspace
    assert balance.product == movement.product == product
    assert product.is_active and product.unit_cost == Decimal("125.0017")
    assert movement.occurred_at == datetime(2026, 12, 14, 8, 30, tzinfo=timezone.utc)
    assert all(value.utcoffset() is not None for value in (
        category.created_at, product.created_at, balance.updated_at, movement.created_at, movement.occurred_at,
    ))

    old_updates = [item.updated_at for item in (category, product, balance)]
    session.execute(text("UPDATE categories SET description = 'Updated directly' WHERE id = :id"), {"id": category.id})
    product.is_active = False
    balance.on_hand = 1
    session.flush()
    session.expire_all()
    assert all(item.updated_at > old for item, old in zip((category, product, balance), old_updates, strict=True))
    assert movement.product_id == product.id


def test_owner_category_and_sku_uniqueness(session):
    owner = uuid4()
    first = category_for(session, owner=owner)
    second = category_for(session, name="hardware")
    assert_rejected(session, Workspace(owner_subject=owner), "uq_workspaces_owner_subject")
    assert_rejected(
        session, Category(workspace_id=first.workspace_id, name=" HARDWARE "), "uq_categories_workspace_name"
    )
    product_for(session, first)
    product_for(session, second, sku=" ab-1 ")
    assert_rejected(
        session, Product(category=first, name="Another bolt", sku=" ab-1 ", base_unit="each"),
        "uq_products_workspace_sku",
    )


def test_cross_workspace_foreign_keys(session):
    first, second = category_for(session), category_for(session)
    product = product_for(session, first)
    assert_rejected(
        session, Product(workspace_id=second.workspace_id, category_id=first.id, sku="XY-1", name="Screw", base_unit="each"),
        "fk_products_workspace_category",
    )
    assert_rejected(
        session, InventoryBalance(workspace_id=second.workspace_id, product_id=product.id, on_hand=1),
        "fk_inventory_balances_workspace_product",
    )
    movement = movement_for(product)
    movement.workspace_id = second.workspace_id
    assert_rejected(session, movement, "fk_stock_movements_workspace_product")
    assert_rejected(
        session, movement_for(product, actor_subject=second.workspace.owner_subject),
        "fk_stock_movements_workspace_actor",
    )


def test_single_non_negative_balance_and_restricted_history(session):
    product = product_for(session, category_for(session))
    assert_rejected(session, InventoryBalance(product=product, on_hand=-1), "ck_inventory_balances_on_hand")
    session.add(InventoryBalance(product=product, on_hand=2))
    session.flush()
    assert_rejected(session, InventoryBalance(product=product, on_hand=1), "inventory_balances_pkey")
    with pytest.raises(IntegrityError, match="fk_inventory_balances_workspace_product"), session.begin_nested():
        session.delete(product)
        session.flush()

    history_product = product_for(session, product.category, sku="HIST-1")
    movement = movement_for(history_product)
    session.add(movement)
    session.flush()
    with pytest.raises(IntegrityError, match="fk_stock_movements_workspace_product"), session.begin_nested():
        session.delete(history_product)
        session.flush()
    assert session.get(StockMovement, movement.id) is not None

    for item, constraint in [
        (product.category, "fk_products_workspace_category"),
        (product.category.workspace, "fk_categories_workspace"),
    ]:
        with pytest.raises(IntegrityError, match=constraint), session.begin_nested():
            session.delete(item)
            session.flush()


def test_movement_quantity_rules(session):
    product = product_for(session, category_for(session))
    for kind, delta in [("received", 1), ("shipped", -1), ("adjusted", 2), ("adjusted", -2)]:
        session.add(movement_for(product, kind, delta))
    session.flush()
    for kind, delta in [
        ("received", 0), ("received", -1), ("shipped", 0), ("shipped", 1),
        ("adjusted", 0), ("invalid", 1), ("received", 9007199254740992),
    ]:
        assert_rejected(session, movement_for(product, kind, delta), "ck_stock_movements_type_quantity")


def test_monetary_constraints(session):
    category = category_for(session)
    for amount, currency in [
        (Decimal("NaN"), "USD"), (Decimal("-0.0001"), "USD"), (Decimal("2"), None), (None, "USD"),
        (Decimal("1"), "usd"), (Decimal("1"), "US"),
    ]:
        assert_rejected(
            session,
            Product(category=category, sku="TEST", name="Bolt", base_unit="each", unit_cost=amount, currency=currency),
            "ck_products_cost_currency",
        )


def test_migration_round_trip_and_unrelated_record_preservation(migration):
    connection, config = migration
    command.upgrade(config, "0001_baseline")
    assert set(inspect(connection).get_table_names()) == {"alembic_version"}
    connection.execute(text("CREATE TABLE baseline_probe (id integer PRIMARY KEY)"))
    connection.execute(text("INSERT INTO baseline_probe VALUES (7)"))
    command.upgrade(config, "head")

    expected = {
        "workspaces", "categories", "products", "inventory_balances", "stock_movements", "product_deletions",
        "suppliers", "supplier_products", "purchase_orders", "purchase_order_items",
        "purchase_receipts", "purchase_receipt_items", "daily_sales_observations", "sales_imports", "replenishment_policies",
    }
    assert set(inspect(connection).get_table_names()) == expected | {"alembic_version", "baseline_probe"}
    assert connection.scalar(text("SELECT id FROM baseline_probe")) == 7
    connection.execute(text("DROP TABLE baseline_probe"))
    command.check(config)

    command.downgrade(config, "0001_baseline")
    assert set(inspect(connection).get_table_names()) == {"alembic_version"}
    assert connection.scalar(text("SELECT to_regprocedure('inventory_set_updated_at()')")) is None
    command.upgrade(config, "head")
    assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0008_product_deletions"
    command.check(config)


def test_stock_posting_migration_preserves_legacy_history_and_guards_downgrade(migration):
    connection, config = migration
    command.upgrade(config, "0002_inventory")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        category = category_for(db)
        item = product_for(db, category)
        key = item.id
        movement_id = connection.execute(text("""
            INSERT INTO stock_movements (workspace_id, product_id, movement_type, quantity_delta, occurred_at)
            VALUES (:workspace, :product, 'received', 4, now()) RETURNING id
        """), {"workspace": item.workspace_id, "product": key}).scalar_one()
        db.commit()

    command.upgrade(config, "head")
    legacy = connection.execute(text("""
        SELECT idempotency_key, on_hand_after FROM stock_movements WHERE id = :id
    """), {"id": movement_id}).one()
    assert legacy == (None, None)
    command.downgrade(config, "0002_inventory")
    assert connection.scalar(text("SELECT quantity_delta FROM stock_movements WHERE id = :id"), {"id": movement_id}) == 4
    command.upgrade(config, "head")
    command.check(config)
    connection.execute(text("""
        INSERT INTO stock_movements (
            workspace_id, product_id, movement_type, quantity_delta, occurred_at, actor_subject,
            idempotency_key, request_hash, on_hand_after
        )
        SELECT p.workspace_id, p.id, 'received', 1, now(), w.owner_subject, gen_random_uuid(), repeat('0', 64), 5
        FROM products p JOIN workspaces w ON w.id = p.workspace_id WHERE p.id = :id
    """), {"id": key})
    with pytest.raises(RuntimeError, match="Stock posting history exists"):
        command.downgrade(config, "0002_inventory")
    assert connection.scalar(text("SELECT count(*) FROM stock_movements WHERE product_id = :id"), {"id": key}) == 2


def test_purchasing_migration_preserves_posted_stock_and_guards_downgrade(migration):
    connection, config = migration
    command.upgrade(config, "0003_stock_posting")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        category = category_for(db)
        product = product_for(db, category)
        db.add(InventoryBalance(product=product, on_hand=9))
        posting = movement_for(
            product, "opened", 9, actor_subject=category.workspace.owner_subject,
            idempotency_key=uuid4(), request_hash="x" * 64, on_hand_after=9, reason="Verified physical count",
        )
        db.add(posting)
        db.flush()
        movement_id, workspace = posting.id, product.workspace_id
        db.commit()

    for revision in ("0004_purchasing", "0003_stock_posting", "0004_purchasing"):
        if revision == "0003_stock_posting":
            command.downgrade(config, revision)
        else:
            command.upgrade(config, revision)
        assert connection.scalar(text("SELECT on_hand_after FROM stock_movements WHERE id = :id"), {"id": movement_id}) == 9
    command.upgrade(config, "head")
    command.check(config)
    connection.execute(text("INSERT INTO suppliers (workspace_id, name) VALUES (:workspace, 'Preserved vendor')"),
                       {"workspace": workspace})
    with pytest.raises(RuntimeError, match="Procurement data exists"):
        command.downgrade(config, "0003_stock_posting")
    assert connection.scalar(text("SELECT count(*) FROM suppliers WHERE workspace_id = :workspace"), {"workspace": workspace}) == 1
