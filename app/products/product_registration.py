from sqlalchemy import func, select, update

from app.products.amazon_scraper import canonical_product_url
from app.models import Item, Product
from app.products.product_quantity import UNITS


def register_products(session_factory, products, associate_tag):
    report = {"registered": [], "conflicts": []}
    names = {row["item"] for row in products}
    if not names:
        return report
    with session_factory.begin() as session:
        items = {
            item.name: item for item in session.scalars(
                select(Item).where(Item.name.in_(names)).order_by(Item.id).with_for_update()
            )
        }
        for row in products:
            item = items.get(row["item"])
            if not item or not item.is_active or item.unit != UNITS[row["item"]]:
                report["conflicts"].append({"asin": row["asin"], "reason": "有効な品目または管理単位を確認できない"})
                continue
            asin = row["asin"]
            product = session.scalar(select(Product).where(Product.asin == asin).with_for_update())
            if product is not None and product.item_id != item.id:
                report["conflicts"].append({"asin": asin, "reason": "既存ASINの品目が選定品目と異なる"})
                continue
            action = "updated" if product is not None else "inserted"
            if product is None:
                product = Product(asin=asin, item_id=item.id)
                session.add(product)
            product.name = row["name"]
            brand = row.get("brand")
            if isinstance(brand, str) and brand.strip() and len(brand) <= 200:
                product.brand = brand.strip()
            product.quantity_per_package = row["quantity"]
            product.price = row["price"]
            product.product_url = canonical_product_url(asin, associate_tag)
            product.image_url = row["image_url"]
            product.is_active = True
            # 制約違反が起きればトランザクション全体をロールバックする。
            session.flush()
            report["registered"].append({"asin": asin, "id": product.id, "action": action})
    return report


def deactivate_migrated_samples(session, confirmed_sample_ids):
    """購入プランの参照移行を確認したサンプルIDだけを無効化する。"""
    product = Product.__table__
    real = product.alias("active_real")
    has_real = select(real.c.id).where(
        real.c.item_id == product.c.item_id,
        real.c.asin.is_not(None),
        real.c.is_active.is_(True),
        real.c.quantity_per_package > 0,
        real.c.price > 0,
        func.length(real.c.image_url) > 0,
        func.length(real.c.product_url) > 0,
    ).exists()
    result = session.execute(
        update(Product).where(
            Product.id.in_(confirmed_sample_ids), Product.asin.is_(None),
            Product.is_active.is_(True), has_real,
        ).values(is_active=False)
    )
    return result.rowcount
