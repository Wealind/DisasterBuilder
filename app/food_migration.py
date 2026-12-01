"""Explicit local migration of the food catalog and its persisted product references."""
import os
import sys
from pathlib import Path

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.import_amazon_products import (
    PRODUCTS_PATH, SELECTION_PATH, plan_selection, load_products, read_json, save_json,
    selection_snapshot,
)
from app.models import Category, Item, Product
from app.products.product_quantity import FOOD_TYPES, UNITS, parse_quantity
from app.products.product_registration import register_products, sync_food_components
from app.products.product_variations import VARIATIONS
from app.seed import GO_ITEMS, ITEMS

LEGACY_FOOD = "非常食"
# These approved seller/manufacturer records specify one side serving per meal box,
# or count the soup packs separately for the rice-and-soup assortment.
VERIFIED_SNACK_PACKS = {
    "B00T2AN1FK": (30, "https://www.kagome.co.jp/products/drink/A8728/ · 190g飲み切り缶×30本、5.5年保存"),

    "B08BZV5NMH": (20, "https://www.imuraya.co.jp/eiyo-kan/?view=pc · 食べきり1本、販売名5本×4箱"),
    "B07FBQDYR8": (10, "https://www.otsuka.co.jp/cmt/product_longlife.php · 2本入り1箱を1回分、販売名10箱"),
    "B0DZBS5GPB": (5, "https://www.imuraya.co.jp/eiyo-kan/?view=pc · チョコえいようかん、食べきり1本×5本"),
    "B0CYH571JJ": (10, "https://www.imuraya.co.jp/eiyo-kan/?view=pc · 食べきり1本、2種各5個計10個"),
    "B00O1JMV6C": (20, "https://www.glico.com/jp/product/nutritional/balanceon/45549/ · 個包装1個、販売名20個"),
    "B00O1JN936": (20, "https://www.glico.com/jp/product/nutritional/balanceon/45553/ · 個包装1個、販売名20個"),
    "B0F2H35JDR": (6, "https://bisco-oshirase.glico.com/ · 1缶30枚（5枚×6パック）、5年6か月保存"),
    "B0DHL3XVPB": (5, "https://www.taisho.co.jp/company/news/2021/20210714000803/ · 100g入り1袋、販売名5袋、5年保存"),
    "B0HJGMZJ73": (10, "https://www.uha-mikakuto.co.jp/manpukubar/ · 食べきり1袋、販売名10袋"),
    "B0HJM756PR": (10, "https://www.uha-mikakuto.co.jp/manpukubar/ · 食べきり1袋、販売名5種×各2袋"),
}

VERIFIED_VEGETABLE_SET = "B01HFUQDPS"
VEGETABLE_SET_SOURCE = "https://www.kagome.co.jp/library/company/news/2016/img/160721001.pdf"

VERIFIED_SIDES = {"B0DZH2CR93", "B0CTHL6CH4", "B01GR32EWU", "B0GK5P5RKC", "B00ANFHXCK"}


def migrate_master(session, catalog):
    category_by_name = {row.name: row for row in session.scalars(select(Category))}
    legacy_category = category_by_name.get("飲料水・食料")
    water = category_by_name.get("飲料水") or Category(name="飲料水", sort_order=0)
    food = category_by_name.get("非常食") or Category(name="非常食", sort_order=1)
    if legacy_category and "非常食" not in category_by_name:
        food = legacy_category
        food.name = "非常食"
    session.add_all([water, food])
    session.flush()
    drinking_water = session.scalar(select(Item).where(Item.name == "飲料水"))
    if drinking_water:
        drinking_water.category_id = water.id

    items = {row.name: row for row in session.scalars(select(Item).where(Item.name.in_(FOOD_TYPES)))}
    go_rules = {name: (kind, rate, weight, volume) for name, kind, rate, weight, volume in GO_ITEMS}
    for order, (name, _, unit, kind, rate, storage, priority, condition) in enumerate(ITEMS, start=1):
        if name not in FOOD_TYPES:
            continue
        item = items.get(name) or Item(name=name)
        item.category_id, item.unit = food.id, unit
        item.calculation_type, item.quantity_per_person_day = kind, rate
        item.storage_type, item.priority, item.condition_type = storage, priority, condition
        item.go_calculation_type, item.go_quantity_per_person_day, item.weight_kg, item.volume_l = go_rules[name]
        item.sort_order = order
        item.is_active = True
        session.add(item)
        items[name] = item
    session.flush()

    legacy = session.scalar(select(Item).where(Item.name == LEGACY_FOOD))
    if legacy:
        legacy.is_active = False
        for product in session.scalars(select(Product).where(Product.item_id == legacy.id)):
            row = catalog.get(product.asin)
            components = row.get("food_components", {}) if row else {}
            product.item_id = items[row["item"] if components else "主食"].id
            if components:
                sync_food_components(session, product, items, components)


def classify_legacy_row(row, retained):
    asin = row["asin"]
    if (row["item"] != LEGACY_FOOD and asin not in VERIFIED_SNACK_PACKS and asin != VERIFIED_VEGETABLE_SET):
        return
    if asin == VERIFIED_VEGETABLE_SET:
        name, quantity = "おかず・スープ", 6
        components = {
            name: {"quantity": 6, "evidence": f"{VEGETABLE_SET_SOURCE} · YH-30の野菜スープ3種各2袋"},
            "栄養補助・お菓子": {"quantity": 6, "evidence": f"{VEGETABLE_SET_SOURCE} · YH-30の野菜ジュース6缶"},
        }
    elif asin in VERIFIED_SNACK_PACKS:
        name = "栄養補助・お菓子"
        quantity, evidence = VERIFIED_SNACK_PACKS[asin]
        components = {name: {"quantity": quantity, "evidence": evidence}}
    elif asin in retained:
        name, quantity = "主食", row["quantity"]
        verification = row.get("meal_verification") or {}
        evidence = verification.get("source_url") or "旧選定で確認した主食数・商品名"
        components = {name: {"quantity": quantity, "evidence": evidence}}
        if asin in VERIFIED_SIDES and verification.get("quantity") == quantity and verification.get("source_url"):
            components["おかず・スープ"] = {"quantity": quantity, "evidence": evidence}
    else:
        candidates = [(name, parse_quantity(name, row["name"])) for name in FOOD_TYPES]
        verified = [(name, result.quantity) for name, result in candidates if result.status == "success"]
        if len(verified) != 1:
            return
        name, quantity = verified[0]
        components = {name: {"quantity": quantity, "evidence": "商品名の明示食数・販売包装"}}
    row.update(item=name, unit=UNITS[name], quantity=quantity, status="success", reason=None, food_components=components)


def run(extra_paths=()):
    if engine.url.get_backend_name() != "postgresql" or engine.url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("このコマンドはローカル PostgreSQL 専用です")
    raw = read_json(PRODUCTS_PATH)
    previous = read_json(SELECTION_PATH)
    old_asins = {entry["asin"] for entry in previous["selected"]}
    canonical = {row["asin"]: row for row in load_products([PRODUCTS_PATH])}
    rows = [canonical[row["asin"]] if row["asin"] in old_asins else row
            for row in load_products([PRODUCTS_PATH, *extra_paths])]
    for row in rows:
        if isinstance(row.get("name"), str) and row["name"]:
            classify_legacy_row(row, old_asins)
    catalog = {row["asin"]: row for row in rows}
    scope = {name: VARIATIONS[name] for name in FOOD_TYPES}
    report = plan_selection(rows, scope, scope, retain_asins=old_asins, expand=True)
    selected_food = {row["asin"] for row in report["selected"]}
    expected = {asin for asin in old_asins if catalog[asin]["item"] in FOOD_TYPES}
    if not expected <= selected_food:
        raise RuntimeError(f"旧食品の選定漏れ: {sorted(expected - selected_food)}")

    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as session:
        migrate_master(session, catalog)
    result = register_products(SessionLocal, report["selected"], os.getenv("AMAZON_ASSOCIATE_TAG", "").strip())
    if result["conflicts"]:
        raise RuntimeError(result["conflicts"])

    save_json(PRODUCTS_PATH, {**raw, "products": rows})
    snapshot = selection_snapshot(report, load_products([PRODUCTS_PATH]))
    snapshot["selected"] = [
        entry for entry in previous["selected"] if catalog[entry["asin"]]["item"] not in {*FOOD_TYPES, LEGACY_FOOD}
    ] + snapshot["selected"]
    snapshot["summary"] = {
        **{name: value for name, value in previous["summary"].items() if name not in {*FOOD_TYPES, LEGACY_FOOD}},
        **snapshot["summary"],
    }
    snapshot["supplemental_selected"] = [
        entry for entry in previous["supplemental_selected"] if entry["asin"] not in selected_food
    ]
    save_json(SELECTION_PATH, snapshot)
    print({name: summary["selected_count"] for name, summary in report["summary"].items()})


if __name__ == "__main__":
    run([Path(path) for path in sys.argv[1:]])
