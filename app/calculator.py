import json
import math
import re
from functools import lru_cache
from pathlib import Path

from app.stock_master import (BY_NAME, EXTERNAL, GO_HOUSEHOLD_ITEMS, LEGACY_NAMES, NO_EXPIRY_ITEMS, SHARED, battery_product_spec, battery_rows, count_value, management_status, scope_rule, source_details, summarize_readiness)
from app.database import SessionLocal
from app.models import Category, Item, Product, ProductFoodComponent
from app.products.product_quantity import FOOD_TYPES, food_types, food_product_kind, normalize_title
from app.products.product_selector import product_specifications


PRIORITY_ORDER = {
    "essential": 0,
    "recommended": 1,
    "optional": 2,
}

def product_expiry_metadata():
    path = Path(__file__).resolve().parent.parent / "data" / "amazon" / "products.json"
    try:
        return _read_product_expiry_metadata(path, path.stat().st_mtime_ns)
    except FileNotFoundError:
        return {}


@lru_cache(maxsize=1)
def _read_product_expiry_metadata(path, _modified_at):
    catalog = json.loads(path.read_text(encoding="utf-8-sig"))
    return {
        row["asin"]: (months if type(months) is int and months > 0 else None, row.get("shelf_life_status"))
        for row in catalog["products"]
        if (months := row.get("shelf_life_months")) is not None or row.get("shelf_life_status")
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
    managed_items: dict | None = None,
    stock_settings: dict | None = None,
    stock_details: dict | None = None,
):

    managed_items = managed_items or {}
    household = {"infants": infants, "seniors": seniors, "pets": pets}
    stock_settings = stock_settings or {}
    stock_details = stock_details or {}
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
        expiry_metadata = product_expiry_metadata()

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
                Product.is_active.is_(True) | Product.asin.is_not(None),
                Product.quantity_per_package > 0,
            )
            .order_by(Product.id)
            .all()
        )

        standard_master = any(item.name == "給水袋・ポリタンク" for item in items)
        item_names = {item.id: item.name for item in items}
        first_aid_id = next((item.id for item in items if item.name == "救急セット"), None)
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

        supplemental = db.query(Item).filter_by(name="絆創膏", is_active=False).first() if standard_master else None
        def managed_scope(row, scope, item_id, state, priority, has_stock=False):
            return management_status(row, scope, item_id, managed_items, household, stock_settings, state, priority, has_stock)

        item_ids = {item.name: item.id for item in items}
        for item in items + ([supplemental] if supplemental is not None and storage_type == "all" else []):

            condition = item.condition_type or "all"

            target_count = group_counts.get(
                condition,
                0,
            )

            master = BY_NAME.get(item.name) if standard_master else None
            if not master and target_count <= 0:
                continue

            item_storage = item.storage_type or "home"

            # ====================================
            # 自宅備蓄数量
            # ====================================

            home_required = 0

            if not master and item_storage in ("home", "both"):

                home_required = 0 if item is supplemental else calculate_quantity(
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

            if not master and item_storage in ("go", "both"):

                go_required = 0 if item is supplemental else calculate_quantity(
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

            home_state = go_state = "out"
            home_priority = go_priority = None
            home_unit = go_unit = item.unit
            if master:
                home_required, home_state, home_priority, home_unit = scope_rule(master, "home", people, days, infants, pets, stock_settings)
                go_required, go_state, go_priority, go_unit = scope_rule(
                    master, "go", people, go_days, infants, pets, stock_settings, backpacks=registered_backpacks
                )
                if item.name == "主食":
                    for other_name in ("離乳食", "介護食"):
                        other = BY_NAME[other_name]
                        for scope, duration in (("home", days), ("go", go_days)):
                            target, state, priority, _ = scope_rule(other, scope, people, duration, infants, pets, stock_settings)
                            if not managed_scope(other, scope, item_ids.get(other_name), state, priority)["managed"]:
                                continue
                            if scope == "home":
                                home_required = max(0, home_required - target)
                            else:
                                go_required = max(0, go_required - target)

            # ====================================
            # 持ち出し重量・容量
            # ====================================

            go_weight = None
            go_volume = None

            if master and not managed_scope(master, "go", item.id, go_state, go_priority)["managed"]:
                go_required = 0

            if go_required > 0 and item.name not in EXTERNAL:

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

            management = {}
            raw_home_owned, raw_go_owned = home_owned, go_owned
            batteries = {}
            shared_owned = 0
            if master:
                details = stock_details.get(str(item.id), {})
                if item.name == "救急セット":
                    home_owned = count_value(details.get("home", {}).get("verified"))
                    go_owned = count_value(details.get("go", {}).get("verified"))
                if item.name == "乾電池":
                    config = stock_settings.get(item.name, {})
                    for scope in ("home", "go"):
                        batteries[scope] = battery_rows(config, details.get(scope, {}).get("specs", {}), scope)
                    home_required, go_required = (sum(row["required"] for row in batteries[scope]) for scope in ("home", "go"))
                    home_owned, go_owned = (sum(row["owned"] for row in batteries[scope]) for scope in ("home", "go"))
                    if config.get("enabled") is not False:
                        home_state, go_state = ("active" if required else "unset" for required in (home_required, go_required))
                    else:
                        home_required = go_required = 0
                        batteries = {}
                if item.name == "ティッシュペーパー":
                    required_unit = details.get("go", {}).get("unit")
                    go_owned = count_value(required_unit) if required_unit is not None else 0
                if item.name in SHARED:
                    shared_owned = min(home_owned, count_value(details.get("home", {}).get("portable")))
                    go_owned += shared_owned

                management = {
                    "home": managed_scope(master, "home", item.id, home_state, home_priority,
                                          bool(raw_home_owned or details.get("home", {}).get("has_stock"))),
                    "go": managed_scope(master, "go", item.id, go_state, go_priority,
                                        bool(raw_go_owned or details.get("go", {}).get("has_stock"))),
                }
                if not management["home"]["managed"]:
                    home_required, home_state = 0, "unmanaged"
                    for row in batteries.get("home", []):
                        row["required"] = row["shortage"] = 0
                if not management["go"]["managed"]:
                    go_required, go_state = 0, "unmanaged"
                    for row in batteries.get("go", []):
                        row["required"] = row["shortage"] = 0

            home_shortage = max(0, home_required - home_owned)
            go_shortage = max(0, go_required - go_owned)
            if batteries:
                home_shortage, go_shortage = (sum(row["shortage"] for row in batteries[scope]) for scope in ("home", "go"))

            # ====================================
            # 表示対象
            # ====================================

            if storage_type == "home":

                if not (management.get("home", {}).get("visible") or home_required or home_state == "unset" or home_owned):
                    continue

                required = home_required
                owned_quantity = home_owned

                shortage = home_shortage

            elif storage_type == "go":

                if not (management.get("go", {}).get("visible") or go_required or go_state == "unset" or go_owned):
                    continue

                required = go_required
                owned_quantity = go_owned

                shortage = go_shortage

            else:

                required = (
                    home_required + go_required
                )

                owned_quantity = (
                    home_owned + go_owned
                )

                shortage = home_shortage + go_shortage

            # ====================================
            # 商品候補の計算
            # ====================================

            candidates = products_by_item.get(
                item.id,
                [],
            )

            product_options = []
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

                shelf_life_months, shelf_life_status = expiry_metadata.get(product.asin, (None, None))
                product_options.append({

                    "id": product.id,
                    "name": product.name,

                    "asin": product.asin,
                    "shelf_life_months": shelf_life_months,
                    "shelf_life_status": shelf_life_status,
                    "brand": product.brand,
                    "first_aid_parts": [part for part in ("絆創膏", "ガーゼ", "包帯", "医療用テープ", "消毒用品", "はさみ", "ピンセット") if part in product.name] if item.name == "救急セット" else [],
                    "battery_spec": battery_product_spec(product.name) if item.name == "乾電池" else None,
                    "specifications": product_specifications(LEGACY_NAMES.get(item.name, item.name), product.name, quantity)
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
                    "url": product.product_url if product.is_active else None,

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
                    "inactive": not product.is_active,
                    "selectable": product.is_active and product.asin is not None and (not food or quantity > 0),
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
                "unit": go_unit if storage_type == "go" else home_unit,
                "home_unit": home_unit,
                "go_unit": go_unit,
                "home_priority": home_priority,
                "go_priority": go_priority,
                "home_state": home_state,
                "go_state": go_state,
                "basis": master.basis if master else None,
                "sources": source_details(master) if master else [],
                "home_rule": master.home if master else None,
                "go_rule": master.go if master else None,
                "go_household": bool(master and item.name in GO_HOUSEHOLD_ITEMS),
                "external": item.name in EXTERNAL,
                "management": management,
                "supplemental": item is supplemental,
                "supplements_item_id": first_aid_id if item is supplemental else None,

                "quantity": required,
                "owned": owned_quantity,
                "shortage": shortage,

                "home_required": home_required,
                "go_required": go_required,

                "home_owned": home_owned,
                "go_owned": go_owned,

                "home_shortage": home_shortage,
                "go_shortage": go_shortage,
                "battery_rows": batteries,
                "shareable": bool(master and item.name in SHARED),
                "shared_owned": shared_owned,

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
                    (go_priority if storage_type == "go" else home_priority or go_priority) or item.priority or "recommended",

                "condition_type": condition,
                "recommended_food": item.name in FOOD_TYPES and (
                    (home_priority or go_priority) == "recommended" if master else item.name != "主食"
                ),

                "product": product_data,

                "product_options": product_options,
                "expiry_tracking": item.name not in NO_EXPIRY_ITEMS,
            })

        # ========================================
        # 並び替え
        # ========================================

        if sort_by == "priority":

            results.sort(
                key=lambda item: (

                    PRIORITY_ORDER.get(
                        item["priority"],
                        99,
                    ),
                    item["shortage"] <= 0,
                )
            )

        # ========================================
        # 重量・容量判定
        # ========================================

        capacity_usage = (
            total_go_volume / backpack_capacity * 100 if backpack_capacity else None
        )

        weight_usage = (
            total_go_weight / max_carry_weight * 100 if max_carry_weight else None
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
            "readiness": summarize_readiness(results) if standard_master else None,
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

            "capacity_usage": round(capacity_usage, 1) if capacity_usage is not None else None,

            "weight_usage": round(weight_usage, 1) if weight_usage is not None else None,

            "capacity_exceeded":
                backpack_capacity > 0 and total_go_volume > backpack_capacity,

            "weight_exceeded":
                max_carry_weight > 0 and total_go_weight > max_carry_weight,

            "unknown_weight_count":
                unknown_weight_count,

            "unknown_volume_count":
                unknown_volume_count,
        }

    finally:

        db.close()
