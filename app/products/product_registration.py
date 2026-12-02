from sqlalchemy import func, select, update

from app.products.amazon_scraper import canonical_product_url
from app.stock_master import LEGACY_NAMES
from app.models import Item, Product, ProductFoodComponent
from app.products.product_quantity import FOOD_TYPES, UNITS


def sync_food_components(session, product, items, components):
    existing = {row.item_id: row for row in session.scalars(
        select(ProductFoodComponent).where(ProductFoodComponent.product_id == product.id)
    )}
    for name, detail in components.items():
        item_id = items[name].id
        component = existing.pop(item_id, None)
        if component is None:
            component = ProductFoodComponent(product_id=product.id, item_id=item_id)
            session.add(component)
        component.quantity = detail["quantity"]
        component.evidence = detail["evidence"]
    for obsolete in existing.values():
        session.delete(obsolete)


def register_products(session_factory, products, associate_tag):
    report = {"registered": [], "conflicts": []}
    names = {row["item"] for row in products}
    if names.intersection(FOOD_TYPES):
        names.update(FOOD_TYPES)
    if not names:
        return report
    current_names = {old: new for new, old in LEGACY_NAMES.items()}
    with session_factory.begin() as session:
        items = {
            item.name: item for item in session.scalars(
                select(Item).where(Item.name.in_(names | {current_names.get(name, name) for name in names})).order_by(Item.id).with_for_update()
            )
        }
        for row in products:
            item = items.get(current_names.get(row["item"], row["item"])) or items.get(row["item"])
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
            if action == "inserted":
                product.is_active = True
            # 制約違反が起きればトランザクション全体をロールバックする。
            session.flush()
            if item.name in FOOD_TYPES:
                components = row.get("food_components") or {
                    item.name: {"quantity": row["quantity"], "evidence": "販売単位の明示食数または個包装の表示"}
                }
                sync_food_components(session, product, items, components)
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
