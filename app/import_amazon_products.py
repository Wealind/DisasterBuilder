import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from app.products import product_quantity, product_selector, product_variations
from app.products.amazon_scraper import AmazonSearchError, scrape_amazon
from app.products.product_quantity import UNITS, parse_quantity, unit_price
from app.products.product_selector import select_products
from app.products.product_variations import VARIATIONS, search_plan


SEARCH_INTERVAL = 60
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "amazon"
PRODUCTS_PATH = DATA_DIR / "products.json"
SELECTION_PATH = DATA_DIR / "selection.json"
SCHEMA_VERSION = 1
PRODUCT_FIELDS = {
    "item", "keyword", "asin", "name", "price", "quantity", "unit", "image_url", "product_url",
    "brand", "status", "reason", "sources", "observed_at", "price_observed_at", "latest_price_status",
    "availability", "meal_verification", "food_components",
    "refresh_observed_at", "last_refresh_status", "shelf_life_months", "shelf_life_source",
    "shelf_life_status",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def _timestamp(value):
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds")
        except ValueError:
            pass
    return None


def _valid_price(value):
    return type(value) is int and 0 < value <= 2_147_483_647


def _merge_product(products, row):
    asin = row.get("asin")
    if not isinstance(asin, str) or len(asin := asin.strip().upper()) != 10 or not (asin.isascii() and asin.isalnum()):
        raise ValueError("Invalid ASIN")
    row = {key: value for key, value in row.items() if key in PRODUCT_FIELDS}
    row["asin"] = asin
    row["observed_at"] = _timestamp(row.get("observed_at"))
    row["price"] = row.get("price") if _valid_price(row.get("price")) else None
    row["price_observed_at"] = _timestamp(row.get("price_observed_at")) if row["price"] is not None else None
    row.setdefault("availability", "unknown")
    if "latest_price_status" not in row:
        row["latest_price_status"] = (
            "observed" if row["price"] is not None
            else "missing" if "価格を取得できません" in (row.get("reason") or "")
            else "not_collected"
        )
    previous = products.get(asin, {})
    sources = []
    for entry in (previous, row):
        if entry:
            for source in entry.get("sources") or [{
                "item": entry.get("item"), "keyword": entry.get("keyword"),
                "variation_id": None, "variation": None,
            }]:
                if source not in sources:
                    sources.append(source)
    observed_at = row["observed_at"]
    previous_at = previous.get("observed_at")
    newer = not previous or bool(observed_at and (not previous_at or observed_at >= previous_at))
    same_item = not previous or row.get("item") == previous.get("item")
    # 商品名・数量・解析結果は同じ観測の組として保持する。
    adopt_details = not previous or (
        row.get("status") == "success" and (previous.get("status") != "success" or (newer and same_item))
    ) or (
        newer and same_item and previous.get("status") != "success" and bool(row.get("name"))
    )
    result = dict(row if adopt_details else previous)
    if previous.get("meal_verification") and row.get("name") == previous.get("name") and not row.get("meal_verification"):
        for key in ("meal_verification", "quantity", "status", "reason", "unit"):
            result[key] = previous[key]
    if previous.get("food_components") and same_item and row.get("name") == previous.get("name") and not result.get("food_components"):
        result.update({key: previous.get(key) for key in ("food_components", "quantity", "status", "reason", "unit")})
    result["sources"] = sources
    for key in ("image_url", "product_url", "brand"):
        result[key] = (row.get(key) or previous.get(key)) if newer else (previous.get(key) or row.get(key))
    price_at = row["price_observed_at"]
    previous_price_at = previous.get("price_observed_at")
    adopt_price = row["price"] is not None and (
        not _valid_price(previous.get("price"))
        or bool(price_at and (not previous_price_at or price_at >= previous_price_at))
    )
    priced = row if adopt_price or not previous else previous
    result["price"] = priced.get("price")
    result["price_observed_at"] = priced.get("price_observed_at")
    result["observed_at"] = observed_at if newer else previous_at
    latest = row if newer else previous
    result["latest_price_status"] = latest["latest_price_status"]
    confirmed = next(
        (entry["availability"] for entry in (latest, previous if newer else row)
         if entry.get("availability") in {"available", "unavailable", "discontinued"}),
        "unknown",
    )
    result["availability"] = confirmed
    latest_refresh = max((entry for entry in (previous, row) if entry.get("refresh_observed_at")),
                         key=lambda entry: entry["refresh_observed_at"], default=None)
    if latest_refresh:
        result.update(refresh_observed_at=latest_refresh["refresh_observed_at"],
                      last_refresh_status=latest_refresh.get("last_refresh_status"))
    shelf_life = next(
        (entry for entry in (row, previous) if entry.get("shelf_life_months")),
        row if row.get("shelf_life_status") else previous,
    )
    for key in ("shelf_life_months", "shelf_life_source", "shelf_life_status"):
        result.pop(key, None)
        if key in shelf_life:
            result[key] = shelf_life[key]
    products[asin] = result


def collect(items, fetch, *, scope=None, searches=None, existing=(), retain_asins=(), sleep=time.sleep):
    scope = scope if scope is not None else {item: VARIATIONS[item] for item in items}
    searches = search_plan(scope) if searches is None else searches
    report = {
        "created_at": now(),
        "mode": "dry_run",
        "interruption": None,
        "summary": {
            item: dict(fetched=0, duplicates=0, success=0, review=0, excluded=0)
            for item in items
        },
        "products": [],
        "requested_searches": searches,
        "completed_searches": [],
        "pending_searches": [],
    }
    merged = {}
    for row in existing:
        _merge_product(merged, row)
    for index, search in enumerate(searches):
        item, keyword = search["item"], search["keyword"]
        try:
            if index:
                sleep(SEARCH_INTERVAL)
            products = fetch(keyword)
        except (AmazonSearchError, KeyboardInterrupt) as exc:
            report["interruption"] = {**search, "reason": str(exc) or "ユーザー操作により中断しました"}
            report["pending_searches"] = searches[index + 1:]
            break

        report["completed_searches"].append(search)
        observed_at = now()
        summary = report["summary"][item]
        for product in products:
            summary["fetched"] += 1
            duplicate = product.asin in merged
            result = parse_quantity(item, product.name)
            summary["duplicates" if duplicate else result.status] += 1
            has_price = _valid_price(product.price)
            _merge_product(merged, {
                "item": item,
                "keyword": keyword,
                "sources": [search],
                **asdict(product),
                "quantity": result.quantity,
                "unit": UNITS[item],
                "status": result.status,
                "reason": result.reason,
                "observed_at": observed_at,
                "price_observed_at": observed_at if has_price else None,
                "latest_price_status": "observed" if has_price else "missing",
                "availability": "unknown",
            })
    for summary in report["summary"].values():
        unique = summary["fetched"] - summary["duplicates"]
        summary["success_rate_percent"] = round(100 * summary["success"] / unique, 2) if unique else None
    report["products"] = list(merged.values())
    report["selection"] = plan_selection(report["products"], items, scope, retain_asins=retain_asins)
    return report


def plan_selection(rows, items, scope, *, retain_asins=(), expand=False):
    report = select_products(rows, items, scope=scope, retain_asins=retain_asins)
    missing = {
        variation["id"]
        for summary in report["summary"].values()
        for variation in summary["variations"]
        if variation["missing_count"] or (expand and len(variation["representative_asins"]) < variation["target"])
    }
    report["search_plan"] = search_plan(scope, missing)
    report["planned_search_count"] = len(report["search_plan"])
    return report


def load_products(paths):
    merged = {}
    for path in paths:
        report = read_json(path)
        rows = report.get("products")
        if rows is None and "schema_version" not in report and isinstance(report.get("selected"), list):
            rows = report["selected"] + report.get("candidates", [])
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("Invalid products")
        # 過去の選定結果は再判定する。以前の選定ラベルやレビュー理由は引き継がない。
        for row in rows:
            _merge_product(merged, row)
    return list(merged.values())


def read_json(path):
    report = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(report, dict):
        raise ValueError("Invalid JSON")
    return report


def save_json(path, report):
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as file:
            temporary = Path(file.name)
            json.dump(report, file, ensure_ascii=False, indent=2, allow_nan=False)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _digest(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def products_id(rows):
    return _digest(sorted(rows, key=lambda row: row["asin"]))


def variations_id():
    # 条件・優先順位で使う関数も識別対象にする。
    return _digest({
        "selection_sources": {
            module.__name__: Path(module.__file__).read_text(encoding="utf-8")
            for module in (product_variations, product_quantity, product_selector)
        },
        "definitions": {
            item: [(v.id, v.name, v.purpose, v.keywords, v.target, v.required, v.supplemental) for v in definitions]
            for item, definitions in VARIATIONS.items()
        },
    })


def selection_snapshot(report, rows):
    return {
        "schema_version": SCHEMA_VERSION,
        "selected_at": now(),
        "products_id": products_id(rows),
        "variations_id": variations_id(),
        "selected": [
            {key: row[key] for key in ("asin", "variation_ids", "selection_reason")}
            for row in report["selected"]
        ],
        "supplemental_selected": [
            {key: row[key] for key in ("asin", "variation_ids", "selection_reason", "features")}
            for row in report["supplemental_selected"]
        ],
        "candidates": [
            {"asin": row["asin"], "reason": row["review_reason"]} for row in report["candidates"]
        ],
        "summary": {
            item: {
                "selected_count": summary["selected_count"],
                "supplemental_count": summary["supplemental_count"],
                "missing_variation_ids": [v["id"] for v in summary["variations"] if v["missing_count"]],
                "variations": [
                    {
                        "id": v["id"], "representative_asins": v["representative_asins"],
                        "candidate_asins": [row["asin"] for row in v["candidates"]],
                        "missing_count": v["missing_count"],
                        "minimum": v["minimum"], "target": v["target"],
                        "supplemental": v["supplemental"],
                    }
                    for v in summary["variations"]
                ],
                "other_reasons": summary["other_reasons"],
            }
            for item, summary in report["summary"].items()
        },
    }


def apply_selection(rows, snapshot, tag, *, items=None):
    if (
        snapshot.get("schema_version") != SCHEMA_VERSION
        or snapshot.get("products_id") != products_id(rows)
        or snapshot.get("variations_id") != variations_id()
    ):
        raise ValueError("商品データまたはバリエーション定義が変更されています。--select で選定し直してください")
    index = {row["asin"]: row for row in rows}
    selected = [index[entry["asin"]] for entry in snapshot["selected"]]
    if len({row["asin"] for row in selected}) != len(selected):
        raise ValueError("選定結果内に重複した ASIN があります")
    if items:
        selected = [row for row in selected if row["item"] in items]
    if not selected:
        return {"registered": [], "conflicts": []}

    from app.database import SessionLocal
    from app.products.product_registration import register_products

    return register_products(SessionLocal, selected, tag)


def _same_path(first, second):
    return first.resolve() == second.resolve() or (
        first.exists() and second.exists() and first.samefile(second)
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Amazon 商品情報を事前収集して確認用 JSON に出力します")
    parser.add_argument("--item", action="append", choices=VARIATIONS, help="対象品目を指定します（複数回指定可）")
    parser.add_argument("--variation", choices=[v.id for values in VARIATIONS.values() for v in values], help="対象バリエーションID")
    parser.add_argument("--output", type=Path, help="検証用の明示出力先（--plan では使用不可）")
    parser.add_argument("--input", type=Path, action="append", default=[], help="収集済み・選定済み JSON。複数指定可")
    parser.add_argument("--select", action="store_true", help="収集済み JSON から商品を選定します")
    parser.add_argument("--plan", action="store_true", help="外部アクセスなしで不足バリエーションと検索計画を出力します")
    parser.add_argument("--missing-only", action="store_true", help="不足バリエーションのみ追加収集します")
    parser.add_argument("--apply", action="store_true", help="選定商品をDBに登録します")
    parser.add_argument("--refresh", type=Path, metavar="FILE", help="国内PCで登録済み商品の更新ファイルを作成します")
    parser.add_argument("--refresh-check", type=Path, metavar="FILE", help="更新ファイルとDBの前提を照合します")
    parser.add_argument("--refresh-apply", type=Path, metavar="FILE", help="Amazonに接続せず更新ファイルをDBに反映します")
    parser.add_argument("--refresh-publish", type=Path, metavar="FILE", help="検証済みファイルをSSHで転送し本番側で検証・反映します")
    parser.add_argument("--refresh-log", type=Path, help="商品更新のJSON Linesログ")
    parser.add_argument("--refresh-asin", action="append", default=[], metavar="ASIN", help="検証時に取得対象の登録済みASINを指定します")
    args = parser.parse_args()
    if args.refresh_asin and (not args.refresh or any(
        not re.fullmatch(r"[A-Z0-9]{10}", asin) for asin in args.refresh_asin
    )):
        parser.error("--refresh-asin には --refresh と有効なASINが必要です")
    refresh_modes = {"collect": args.refresh, "check": args.refresh_check,
                     "apply": args.refresh_apply, "publish": args.refresh_publish}
    if sum(map(bool, (args.select, args.plan, args.missing_only, args.apply, *refresh_modes.values()))) > 1:
        parser.error("収集・選定・登録・商品更新の操作は同時に指定できません")
    for mode, path in refresh_modes.items():
        if path is None:
            continue
        if args.item or args.variation or args.input or args.output:
            parser.error("商品更新には通常収集の絞り込みや入出力指定を併用できません")
        if path.resolve() in {PRODUCTS_PATH.resolve(), SELECTION_PATH.resolve()} or path.resolve().parent == ROOT:
            parser.error("更新ファイルは正本・選定結果・プロジェクト直下と別のパスを指定してください")
        log_path = args.refresh_log or DATA_DIR / "archive" / "product-refresh.log"
        if log_path.resolve() in {PRODUCTS_PATH.resolve(), SELECTION_PATH.resolve()}:
            parser.error("ログは商品データと別のパスを指定してください")
        load_dotenv(ROOT / ".env")
        from app.products.product_refresh import run_refresh
        return run_refresh(mode, path, log_path=log_path, digest=_digest, read_json=read_json,
                           save_json=save_json, interval=SEARCH_INTERVAL, asins=args.refresh_asin)
    if args.refresh_log:
        parser.error("--refresh-log は商品更新の操作と併用してください")
    if args.plan and args.output:
        parser.error("--plan はファイルに書き込みません。--output は指定できません")
    if args.apply and (args.variation or args.input):
        parser.error("--apply は標準の products.json と selection.json を使用します")
    scope = {
        item: tuple(v for v in variations if not args.variation or v.id == args.variation)
        for item, variations in VARIATIONS.items()
        if (not args.item or item in args.item)
        and (item not in {"ペットフード", "非常食"} or args.item or args.variation)
    }
    scope = {item: variations for item, variations in scope.items() if variations}
    if not scope:
        parser.error("--item と --variation の品目が一致しません")
    items = list(scope)
    output = args.output
    if output and output.resolve().parent == ROOT:
        parser.error("プロジェクト直下には出力できません。data/amazon/archive/ などを指定してください")
    if output is None and not (args.plan or args.apply):
        output = SELECTION_PATH if args.select else PRODUCTS_PATH
    if args.select and (args.item or args.variation or args.input) and _same_path(output, SELECTION_PATH):
        parser.error("絞り込みや入力指定を伴う選定では標準の selection.json と異なる --output を指定してください")
    if output and (
        any(_same_path(output, path) for path in args.input)
        or ((args.select or args.apply) and _same_path(output, PRODUCTS_PATH))
        or (not args.select and _same_path(output, SELECTION_PATH))
    ):
        parser.error("入力または別種の標準 JSON と異なる出力先を指定してください")

    paths = args.input or [PRODUCTS_PATH]
    if not args.input and not PRODUCTS_PATH.exists() and not (args.plan or args.select or args.apply or args.missing_only):
        paths = []
    try:
        rows = load_products(paths)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"入力 JSON を読み込めません: {exc}\n")

    retain_asins = ()
    if not args.input and (args.select or args.plan or args.missing_only) and SELECTION_PATH.exists():
        try:
            retain_asins = [entry["asin"] for entry in read_json(SELECTION_PATH)["selected"]]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.exit(2, f"既存の選定結果を読み込めません: {exc}\n")

    if args.select or args.plan:
        report = plan_selection(rows, items, scope, retain_asins=retain_asins, expand=not args.input)
        report["mode"] = "search_plan" if args.plan else "selection_preview"
        report["sources"] = [path.name for path in paths]
        return 0 if write_report(output, report, snapshot=selection_snapshot(report, rows) if args.select else None) else 1

    load_dotenv(ROOT / ".env")
    tag = os.getenv("AMAZON_ASSOCIATE_TAG", "").strip()
    if args.apply:
        from sqlalchemy.exc import SQLAlchemyError

        try:
            registration = apply_selection(rows, read_json(SELECTION_PATH), tag, items=args.item)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"選定結果を適用できません: {exc}", file=sys.stderr)
            return 1
        except (SQLAlchemyError, RuntimeError):
            print("DB登録に失敗しました。接続設定またはDB制約を確認してください", file=sys.stderr)
            return 1
        saved = write_report(output, {"mode": "apply", "registration": registration})
        return 1 if not saved or registration["conflicts"] else 0

    def fetch(keyword):
        print(f"検索中: {keyword}", file=sys.stderr, flush=True)
        return scrape_amazon(keyword, associate_tag=tag)

    try:
        searches = plan_selection(rows, items, scope, retain_asins=retain_asins, expand=not args.input)["search_plan"] if args.missing_only else None
        report = collect(items, fetch, scope=scope, searches=searches, existing=rows, retain_asins=retain_asins)
    except ModuleNotFoundError as exc:
        if exc.name != "playwright":
            raise
        parser.exit(2, "Playwright をインストールしてください (requirements.txt)。\n")
    snapshot = {key: value for key, value in report.items() if key != "selection"}
    snapshot["schema_version"] = SCHEMA_VERSION
    report["products"] = [
        {
            **row,
            "unit_price": unit_price(row["price"], row.get("quantity")) if row.get("status") == "success" else None,
        }
        for row in report["products"]
    ]
    return 1 if not write_report(output, report, snapshot=snapshot) or report["interruption"] else 0


def write_report(output: Path | None, report: dict, *, snapshot=None) -> bool:
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if sys.stdout.encoding:
        try:
            payload.encode(sys.stdout.encoding)
        except UnicodeEncodeError:
            payload = json.dumps(report, ensure_ascii=True, indent=2)
    print(payload)
    if output is None:
        return True
    try:
        save_json(output, snapshot if snapshot is not None else report)
    except (OSError, ValueError) as exc:
        print(f"JSON を保存できませんでした: {exc}", file=sys.stderr)
        return False
    print(f"JSON: {output}", file=sys.stderr)
    return True


if __name__ == "__main__":
    raise SystemExit(main())
