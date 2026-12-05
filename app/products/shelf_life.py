"""商品マスタの保存期間をローカル PostgreSQL に反映する。"""

import json

from sqlalchemy import text

from app.database import engine
from app.import_amazon_products import PRODUCTS_PATH
from app.stock_master import NO_EXPIRY_ITEMS


def sync_shelf_life():
    if engine.url.get_backend_name() != "postgresql" or engine.url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("ローカル PostgreSQL を指定してください")
    catalog = json.loads(PRODUCTS_PATH.read_text(encoding="utf-8-sig"))
    metadata = {
        row["asin"]: (row.get("shelf_life_months"), row.get("shelf_life_status"), row.get("shelf_life_source"))
        for row in catalog["products"]
    }
    with engine.begin() as connection:
        connection.execute(text("""
            ALTER TABLE products
                ADD COLUMN IF NOT EXISTS shelf_life_months integer,
                ADD COLUMN IF NOT EXISTS shelf_life_status text,
                ADD COLUMN IF NOT EXISTS shelf_life_source text
        """))
        updates = []
        products = connection.execute(text("""
            SELECT p.id, p.asin, i.name
            FROM products p JOIN items i ON i.id = p.item_id
            ORDER BY p.id FOR UPDATE OF p
        """))
        for product_id, asin, item in products:
            if asin is None:
                months = None
                status = "not_required" if item in NO_EXPIRY_ITEMS else "unknown"
                source = "期限管理対象外の品目のサンプル。" if status == "not_required" else "サンプルのため製造元や規格を特定できない。"
            else:
                months, status, source = metadata[asin]
            if status is None:
                continue
            if status not in {"registered", "review", "unknown", "not_required"} or not source:
                raise ValueError(f"保存期間の分類または根拠が不正です: {asin}")
            if status == "registered":
                if type(months) is not int or months <= 0:
                    raise ValueError(f"保存期間の月数が不正です: {asin}")
            elif months is not None:
                raise ValueError(f"月数がある商品は登録済みにしてください: {asin}")
            updates.append(dict(id=product_id, months=months, status=status, source=source))
        if not updates:
            return 0
        return connection.execute(text("""
            UPDATE products SET shelf_life_months = :months, shelf_life_status = :status,
                shelf_life_source = :source
            WHERE id = :id AND (shelf_life_months, shelf_life_status, shelf_life_source)
                IS DISTINCT FROM (:months, :status, :source)
        """), updates).rowcount


if __name__ == "__main__":
    print(f"更新件数: {sync_shelf_life()}")
