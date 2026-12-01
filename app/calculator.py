import math
import re

from app.database import SessionLocal
from app.models import Category, Item, Product, ProductFoodComponent
from app.products.product_quantity import FOOD_TYPES, food_types, food_product_kind, normalize_title
from app.products.product_selector import product_specifications


PRIORITY_ORDER = {
    "essential": 0,
    "recommended": 1,
    "optional": 2,
}


def calculate_quantity(
    calc_type,
    daily_rate,
    fixed_rate,
    target_count,
    days,
):

    if calc_type in ("person_day", "pet_day"):

        quantity = (
            target_count * days * (daily_rate or 0)
        )

    elif calc_type == "group_day":

        quantity = days * (daily_rate or 0)

    elif calc_type == "person":

        quantity = target_count * (
            fixed_rate if fixed_rate is not None else 1
        )

    elif calc_type == "fixed":

        quantity = fixed_rate or 0

    else:

        raise ValueError(
            f"Unknown calculation type: {calc_type}"
        )

    return math.ceil(quantity)


def food_details(name, components):
    title = normalize_title(name)
    evidence = " ".join(row["evidence"] for row in components.values())
    matches = re.findall(r"(?<![\d.])\d+(?:\.\d+)?年(?:間)?(?:\d+か月)?(?:長期)?保存|\d+(?:\.\d+)?\s*(?:g|ml)(?![a-z])", title + " " + evidence)
    if re.search(r"調理不要|水不要|そのまま食べられる|加熱不要", title):
        matches.append("調理不要・そのままの記載あり")
    if re.search(r"水またはお湯|水かお湯|水または湯|水で戻", title):
        matches.append("水・お湯の調理表記あり")
    elif re.search(r"お湯で|お湯を注|熱湯|湯せん|湯煎|電子レンジ", title):
        matches.append("お湯・加熱の調理表記あり")
    return list(dict.fromkeys(matches))


def calculate_supplies(
    adults: int,
    children: int,
    days: int,
    owned: dict | None = None,
    infants: int = 0,
    seniors: int = 0,
    pets: int = 0,
    storage_type: str = "all",
    go_days: int = 1,
    backpack_capacity: float = 30,
    max_carry_weight: float = 10,
    owned_go: dict | None = None,
    sort_by: str = "category",
    selected_products: dict | None = None,
    registered_backpacks: int | None = None,
):

    people = adults + children

    owned = owned or {}
    owned_go = owned_go or {}
    selected_products = selected_products or {}

    group_counts = {
        "all": people,
        "infant": infants,
        "senior": seniors,
        "pet": pets,
    }

    db = SessionLocal()

    try:

        # ====================================
        # 用品マスター
        # ====================================

        items = (
            db.query(Item)
            .join(Category)
            .filter(Item.is_active.is_(True))
            .order_by(
                Category.sort_order,
                Item.sort_order,
            )
            .all()
        )

        # ====================================
        # 商品マスター
        # ====================================

        products = (
            db.query(Product)
            .filter(
                Product.is_active.is_(True),
                Product.quantity_per_package > 0,
            )
            .order_by(Product.id)
            .all()
        )

        item_names = {item.id: item.name for item in items}
        legacy_food_id = db.query(Item.id).filter(Item.name == "非常食", Item.is_active.is_(False)).scalar()
        food_components = {}
        for component in db.query(ProductFoodComponent).all():
            food_components.setdefault(component.product_id, {})[component.item_id] = {
                "quantity": component.quantity, "evidence": component.evidence,
                "item": item_names.get(component.item_id),
            }

        products_by_item = {}
        for product in products:
            for item_id in set(food_components.get(product.id, {})) | {product.item_id}:
                products_by_item.setdefault(item_id, []).append(product)

        results = []

        total_price = 0
        has_unpriced_items = False
        has_sample_products = False

        total_go_weight = 0
        total_go_volume = 0

        unknown_weight_count = 0
        unknown_volume_count = 0

        for item in items:

            condition = item.condition_type or "all"

            target_count = group_counts.get(
                condition,
                0,
            )

            if target_count <= 0:
                continue

            item_storage = item.storage_type or "home"

            # ====================================
            # 自宅備蓄数量
            # ====================================

            home_required = 0

            if item_storage in ("home", "both"):

                home_required = calculate_quantity(
                    item.calculation_type,
                    item.quantity_per_person_day,
                    item.fixed_quantity,
                    target_count,
                    days,
                )

            # ====================================
            # 非常持ち出し数量
            # ====================================

            go_required = 0

            if item_storage in ("go", "both"):

                go_required = calculate_quantity(
                    item.go_calculation_type
                    or item.calculation_type,

                    item.go_quantity_per_person_day
                    if item.go_calculation_type
                    else item.quantity_per_person_day,

                    item.go_fixed_quantity
                    if item.go_calculation_type
                    else item.fixed_quantity,

                    target_count,
                    go_days,
                )

            # ====================================
            # 持ち出し重量・容量
            # ====================================

            go_weight = None
            go_volume = None

            if go_required > 0:

                if item.weight_kg is not None:

                    go_weight = (
                        go_required * item.weight_kg
                    )

                    total_go_weight += go_weight

                else:

                    unknown_weight_count += 1

                if item.volume_l is not None:

                    go_volume = (
                        go_required * item.volume_l
                    )

                    total_go_volume += go_volume

                else:

                    unknown_volume_count += 1

            # ====================================
            # 所有済み数量
            # ====================================

            home_owned = max(
                0,
                float(owned.get(str(item.id), 0))
            )

            go_owned = max(
                0,
                float(owned_go.get(str(item.id), 0))
            )
            if item.name == "防災リュック" and registered_backpacks is not None:
                go_owned = registered_backpacks

            # ====================================
            # 表示対象
            # ====================================

            if storage_type == "home":

                if home_required <= 0:
                    continue

                required = home_required
                owned_quantity = home_owned

                shortage = max(
                    0,
                    home_required - home_owned
                )

            elif storage_type == "go":

                if go_required <= 0:
                    continue

                required = go_required
                owned_quantity = go_owned

                shortage = max(
                    0,
                    go_required - go_owned
                )

            else:

                required = (
                    home_required + go_required
                )

                owned_quantity = (
                    home_owned + go_owned
                )

                shortage = (
                    max(0, home_required - home_owned)
                    + max(0, go_required - go_owned)
                )

            # ====================================
            # 商品候補の計算
            # ====================================

            candidates = products_by_item.get(
                item.id,
                [],
            )

            product_options = []
            has_real_products = any(product.asin is not None for product in candidates)

            for product in candidates:
                components = food_components.get(product.id, {})
                food = item.name in FOOD_TYPES
                quantity = (components.get(item.id, {}).get("quantity", 0) if food else product.quantity_per_package)
                packages = math.ceil(shortage / quantity) if quantity else 0

                purchase_quantity = (
                    packages
                    * quantity
                )

                subtotal = None
                unit_price = None

                if product.price is not None:

                    subtotal = (
                        packages * product.price
                    )

                    if quantity:
                        unit_price = round(product.price / quantity, 2)

                product_options.append({

                    "id": product.id,
                    "name": product.name,

                    "asin": product.asin,
                    "brand": product.brand,
                    "specifications": product_specifications(item.name, product.name, quantity)
                    if product.asin is not None else [],
                    **({
                        "food_types": food_types(item.name, product.name + " " + components.get(item.id, {}).get("evidence", "")) or (["その他の主食"] if item.name == "主食" and quantity else []),
                        "package_kind": food_product_kind(product.name, len(components)),
                        "food_components": components,
                        "billing_item_id": product.item_id,
                        "original_quantity": product.quantity_per_package,
                        "food_details": food_details(product.name, components),
                    } if food else {}),

                    "image_url": product.image_url,
                    "url": product.product_url,

                    "quantity_per_package": quantity,

                    "price": product.price,
                    "unit_price": unit_price,

                    "packages": packages,
                    "subtotal": subtotal,

                    "purchase_quantity":
                        purchase_quantity,

                    "surplus_quantity": max(
                        0,
                        purchase_quantity - shortage,
                    ),

                    "weight_kg": product.weight_kg,
                    "volume_l": product.volume_l,

                    "is_sample": product.asin is None,
                    "selectable": (not food or quantity > 0) and (not has_real_products or product.asin is not None),
                })

            # ====================================
            # 選択商品の取得
            # ====================================

            selected_id = selected_products.get(
                str(item.id)
            )

            product_data = next(
                (
                    product
                    for product in product_options
                    if product["id"] == selected_id
                ),
                None,
            )

            # ====================================
            # 合計金額
            # ====================================

            if shortage > 0:

                if product_data is not None and product_data.get("billing_item_id", item.id) == item.id:

                    if product_data["subtotal"] is not None:

                        total_price += product_data["subtotal"]

                    else:

                        has_unpriced_items = True

                    if product_data["is_sample"]:

                        has_sample_products = True


            # ====================================
            # 結果
            # ====================================

            results.append({

                "id": item.id,
                "category": item.category.name,
                "name": item.name,
                "unit": item.unit,

                "quantity": required,
                "owned": owned_quantity,
                "shortage": shortage,

                "home_required": home_required,
                "go_required": go_required,

                "home_owned": home_owned,
                "go_owned": go_owned,

                "home_shortage": max(
                    0, home_required - home_owned
                ),

                "go_shortage": max(
                    0, go_required - go_owned
                ),

                "go_weight": (
                    round(go_weight, 3)
                    if go_weight is not None
                    else None
                ),

                "go_volume": (
                    round(go_volume, 3)
                    if go_volume is not None
                    else None
                ),

                "storage_type": item_storage,

                "priority":
                    item.priority or "recommended",

                "condition_type": condition,
                "recommended_food": item.name in FOOD_TYPES and item.name != "主食",

                "product": product_data,

                "product_options": product_options,
            })

        # ========================================
        # 並び替え
        # ========================================

        if sort_by == "priority":

            results.sort(
                key=lambda item: (

                    item["shortage"] <= 0,

                    PRIORITY_ORDER.get(
                        item["priority"],
                        99,
                    ),
                )
            )

        # ========================================
        # 重量・容量判定
        # ========================================

        capacity_usage = (
            total_go_volume / backpack_capacity * 100
        )

        weight_usage = (
            total_go_weight / max_carry_weight * 100
        )

        # ========================================
        # API返却データ
        # ========================================

        return {

            "adults": adults,
            "children": children,
            "people": people,

            "days": days,
            "go_days": go_days,

            "infants": infants,
            "seniors": seniors,
            "pets": pets,

            "storage_type": storage_type,

            "items": results,
            "legacy_food_id": legacy_food_id,

            "total_price": (
                None if has_unpriced_items
                else total_price
            ),

            "known_total_price": total_price,

            "has_unpriced_items": has_unpriced_items,

            "has_sample_products": has_sample_products,

            "backpack_capacity": backpack_capacity,
            "max_carry_weight": max_carry_weight,

            "total_go_weight": round(
                total_go_weight,
                2,
            ),

            "total_go_volume": round(
                total_go_volume,
                2,
            ),

            "capacity_usage": round(
                capacity_usage,
                1,
            ),

            "weight_usage": round(
                weight_usage,
                1,
            ),

            "capacity_exceeded":
                total_go_volume > backpack_capacity,

            "weight_exceeded":
                total_go_weight > max_carry_weight,

            "unknown_weight_count":
                unknown_weight_count,

            "unknown_volume_count":
                unknown_volume_count,
        }

    finally:

        db.close()
