"""Run only in the disposable PostgreSQL and JWT browser-test stack."""

import json
import os
from uuid import UUID

import jwt
import uvicorn
from sqlalchemy import inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_engine
from app.models import Category, InventoryBalance, Product, Workspace


def main():
    settings = get_settings()
    url = make_url(settings.database_url.get_secret_value())
    if (
        settings.environment != "test"
        or settings.supabase_url != "https://inventory-fixture.example.test"
        or url.host != "127.0.0.1"
        or url.database != "stockpilot_inventory_e2e"
        or url.query
    ):
        raise RuntimeError("The inventory browser fixture requires its isolated test environment.")

    def fixture_jwks(_client):
        return {"keys": [json.loads(os.environ["INVENTORY_E2E_PUBLIC_JWK"])]}

    jwt.PyJWKClient.fetch_data = fixture_jwks
    engine = get_engine()
    if "products" not in inspect(engine).get_table_names():
        raise RuntimeError("Apply the real migrations before running the browser tests.")
    with Session(engine) as db, db.begin():
        subject = UUID(os.environ["INVENTORY_E2E_ZERO_SUBJECT"])
        category = Category(name="Managed stock", workspace=Workspace(owner_subject=subject))
        db.add(InventoryBalance(on_hand=0, product=Product(
            category=category, sku="ZERO-STOCK-01", name="Recorded zero", base_unit="each", reorder_threshold=4,
        )))
    uvicorn.run("app.main:app", host="0.0.0.0", port=8105, access_log=False)


if __name__ == "__main__":
    main()
