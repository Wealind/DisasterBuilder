"""Transfer catalog rows with stable IDs between PostgreSQL versions."""

import argparse
import json
from pathlib import Path

from sqlalchemy import func, select, text

from app.database import Base, engine
from app.models import Category, Item, Product, ProductFoodComponent


TABLES = (Category.__table__, Item.__table__, Product.__table__, ProductFoodComponent.__table__)


def read_catalog(connection):
    result = {}
    for table in TABLES:
        query = select(table).order_by(*table.primary_key)
        if table.name == "products":
            query = query.where(Product.asin.is_not(None))
        if table.name == "product_food_components":
            query = query.where(
                ProductFoodComponent.product_id.in_(select(Product.id).where(Product.asin.is_not(None)))
            )
        result[table.name] = [dict(row) for row in connection.execute(query).mappings()]
    return result


def validate_catalog(data):
    if set(data) != {table.name for table in TABLES}:
        raise ValueError("Unexpected catalog tables")
    if not all(data[name] for name in ("categories", "items", "products")):
        raise ValueError("Catalog is incomplete")
    if any(not row["asin"] for row in data["products"]):
        raise ValueError("Catalog contains sample products")


def export_catalog(path):
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
        with connection.begin():
            connection.execute(text("SET TRANSACTION READ ONLY"))
            data = read_catalog(connection)
    validate_catalog(data)
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    return data


def import_catalog(path):
    if engine.url.database != "disaster_builder" or engine.url.username != "disaster_builder_app":
        raise ValueError("Expected the dedicated production database and role")
    data = json.loads(path.read_text(encoding="utf-8"))
    validate_catalog(data)
    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        connection.execute(text("LOCK TABLE categories, items, products, product_food_components IN ACCESS EXCLUSIVE MODE"))
        counts = {table.name: connection.scalar(select(func.count()).select_from(table)) for table in TABLES}
        if any(counts.values()):
            expected = {name: len(rows) for name, rows in data.items()}
            if counts != expected or read_catalog(connection) != data:
                raise ValueError("The target catalog already contains different data")
            return data
        for table in TABLES:
            if data[table.name]:
                connection.execute(table.insert(), data[table.name])
        if read_catalog(connection) != data:
            raise ValueError("Catalog verification failed")
        for table in TABLES[:3]:
            connection.execute(text(
                f"SELECT setval(pg_get_serial_sequence(:table_name, 'id'), "
                f"coalesce(max(id), 1), count(*) > 0) FROM {table.name}"
            ), {"table_name": table.name})
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("export", "import"))
    parser.add_argument("file", type=Path)
    arguments = parser.parse_args()
    operation = export_catalog if arguments.action == "export" else import_catalog
    print({name: len(rows) for name, rows in operation(arguments.file).items()})
