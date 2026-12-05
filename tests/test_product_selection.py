import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.import_amazon_products import main
from app import import_amazon_products as cli
from app.products.product_selector import select_products

with patch.dict(os.environ, {"DATABASE_URL": "sqlite://"}):
    from app.database import Base
    from app.models import Category, Item, Product
    from app.products.product_registration import deactivate_migrated_samples, register_products


def water(asin="B000000001", name="保存水 5年保存 500ml×24本", quantity=12, **changes):
    return {
        "item": "飲料水", "asin": asin, "name": name, "quantity": quantity,
        "unit": "L", "price": 2400, "status": "success",
        "image_url": "https://example.test/water.jpg",
        "product_url": f"https://www.amazon.co.jp/dp/{asin}",
        **changes,
    }


class SelectionTests(unittest.TestCase):
    def test_lantern_usb_output_does_not_imply_rechargeable(self):
        rechargeable = next(v for v in cli.VARIATIONS["LEDランタン"] if v.id == "lantern-usb")
        self.assertTrue(rechargeable.matches({"title": "ledランタン usb-c充電式"}))
        self.assertFalse(rechargeable.matches({"title": "ledランタン 乾電池式 usb出力"}))

    def test_retained_product_stays_even_when_variation_is_filled(self):
        rows = [water("B000000001"), water("B000000002")]
        bulk = next(v for v in cli.VARIATIONS["飲料水"] if v.id == "water-500ml-bulk")
        report = select_products(rows, ["飲料水"], scope={"飲料水": (replace(bulk, target=1),)},
                                 retain_asins=["B000000002"])
        self.assertEqual([row["asin"] for row in report["selected"]], ["B000000002"])

    def test_expansion_rejects_ambiguous_quantities_and_accessories(self):
        from app.products.product_quantity import parse_quantity

        self.assertEqual(parse_quantity("マスク", "不織布マスク プリーツ 大人・子供用 3サイズ 51枚").status, "review")
        self.assertEqual(parse_quantity("カセットコンロ", "ストーブ風防 カセットコンロ風防 折りたたみ式").status, "excluded")
        self.assertEqual(parse_quantity("使い捨てカイロ", "使い捨てカイロ 貼る 30枚 1個").status, "review")
        self.assertEqual(parse_quantity("生理用品", "ソフィ 生理用ナプキン 夜用 12枚×3個").quantity, 1)
        self.assertEqual(parse_quantity("生理用品", "ロリエ 生理用ナプキン 昼用 アソート").status, "review")

    def test_bag_capacity_variations_require_distinct_uses(self):
        bags = cli.VARIATIONS["ポリ袋"]
        compact = next(v for v in bags if v.id == "bags-compact")
        standard = next(v for v in bags if v.id == "bags-standard")
        large = next(v for v in bags if v.id == "bags-large")
        self.assertTrue(compact.matches({"title": "ポリ袋 10l 30枚"}))
        self.assertFalse(compact.matches({"title": "ポリ袋 110l 30枚"}))
        self.assertFalse(large.matches({"title": "ポリ袋 10l 30枚"}))
        self.assertTrue(standard.matches({"title": "ポリ袋 45l 30枚"}))
        self.assertFalse(large.matches({"title": "ポリ袋 45l 30枚"}))
        self.assertTrue(large.matches({"title": "ポリ袋 70l 30枚"}))

    def test_cli_plans_multiple_items_without_scheduling_unrelated_searches(self):
        output = io.StringIO()
        with (
            patch("sys.argv", ["cli", "--plan", "--item", "ポリ袋", "--item", "乾電池"]),
            patch.object(cli, "load_products", return_value=[]),
            redirect_stdout(output),
        ):
            self.assertEqual(main(), 0)
        report = json.loads(output.getvalue())
        self.assertEqual({search["item"] for search in report["search_plan"]}, {"ポリ袋", "乾電池"})

    def test_report_stays_json_on_windows_console(self):
        output = io.BytesIO()
        payload = {"title": "容量ℓ 🔦"}
        with io.TextIOWrapper(output, encoding="cp932") as console:
            with redirect_stdout(console):
                self.assertTrue(cli.write_report(None, payload))
            console.flush()
            self.assertEqual(json.loads(output.getvalue().decode("cp932")), payload)

    def test_search_scope_covers_purchasable_master_items(self):
        from app.products.product_quantity import UNITS
        from app.seed import ITEMS
        from app.stock_master import MASTER

        personal_preparation = {"常備薬・処方薬", "緊急連絡先メモ", "現金・小銭"}
        expected = {row[0]: row[2] for row in ITEMS if row[0] not in personal_preparation}
        # 本人の既存品・個別手配を前提とする用品と、洗浄用品単体では
        # 充足できない入れ歯の一式を汎用の商品候補にしない。
        excluded = {
            "常備薬・処方薬", "緊急連絡先メモ", "現金", "お薬手帳",
            "予備の眼鏡・コンタクトレンズ", "身分証明書等のコピー",
            "履き物", "ペット用常備薬", "入れ歯・洗浄用品",
        }
        expected.update({row.name: row.unit.split(" / ")[0] for row in MASTER if row.legacy_id is None and row.name not in excluded})
        self.assertEqual({name: unit for name, unit in UNITS.items() if name != "非常食"}, expected)
        self.assertEqual(set(cli.VARIATIONS) - {"非常食"}, set(expected))
        variation_ids = [v.id for values in cli.VARIATIONS.values() for v in values]
        self.assertEqual(len(variation_ids), len(set(variation_ids)))

    def test_new_stock_quantities_preserve_package_counts_and_compatibility(self):
        from app.products.product_quantity import parse_quantity

        examples = [
            ("口腔ケア用品", "歯みがきティッシュ10枚入 12個セット", 120),
            ("身体拭きシート", "からだふきシート 大判 30枚入×3個セット（計90枚）", 90),
            ("身体拭きシート", "個包装 からだふき 超大判 25本入り 1枚で全身を拭ける", 25),
            ("使い捨て手袋", "ニトリル手袋 100枚入り Mサイズ", 50),
            ("使い捨て手袋", "ニトリル手袋 101枚入り Mサイズ", None),
            ("使い捨て手袋", "ニトリル手袋 100/300/500/1000枚入", None),
            ("補聴器用電池", "補聴器用空気電池 PR41 6粒×3パック", 18),
            ("補聴器用電池", "補聴器用空気電池 PR41 6粒入り 5シートセット", 30),
            ("補聴器用電池", "補聴器用空気電池 PR41 PR48 6粒", None),
            ("給水袋・ポリタンク", "防災リュック 32点セット 給水袋 保存水 軍手", None),
            ("給水袋・ポリタンク", "ウォータータンク用コック 5L 10L 20Lタンク用", None),
            ("耐熱調理用ポリ袋", "調理用ポリ袋 50枚入り レンジのみ 湯せん不可", None),
            ("割り箸・使い捨てスプーン", "個包装 割り箸 100膳入り", 100),
            ("割り箸・使い捨てスプーン", "個包装 割り箸 100本入り", None),
            ("割り箸・使い捨てスプーン", "使い捨てスプーン 100本入り", 100),
            ("離乳食", "常温 離乳食 9ヶ月から 10食入り", 10),
            ("離乳食", "冷凍 離乳食 9ヶ月から 10食入り", None),
            ("離乳食", "常温 離乳食 7-10ヶ月頃 12食セット", None),
            ("離乳食", "離乳食 9ヶ月頃から 1食分の野菜 7種×2袋", None),
            ("吸水パッド", "尿とりパッドなしでも長時間安心パンツ Sサイズ 16枚", None),
            ("救急セット", "救急セット 20点 救急基本セット F-2485", 1),
            ("救急セット", "救急セット 124点 ファーストエイドキット 2セット入り", 2),
        ]
        for item, title, quantity in examples:
            with self.subTest(item=item, title=title):
                self.assertEqual(parse_quantity(item, title).quantity, quantity)

    def test_documented_care_meals_require_matching_evidence_and_grade(self):
        row = water(
            item="介護食", name="常温 介護食 舌でつぶせる 白がゆとおかず12個セット",
            unit="食", quantity=6,
            meal_verification={
                "kind": "retail-portions", "quantity": 6, "source_url": "https://example.test/spec",
                "evidence": "白がゆ6個とおかず6個の組み合わせ",
            },
        )
        self.assertEqual(len(select_products([row], ["介護食"])["selected"]), 1)
        self.assertEqual(select_products([{**row, "quantity": 12}], ["介護食"])["selected"], [])
        self.assertEqual(select_products([{**row, "name": row["name"] + " 冷凍"}], ["介護食"])["selected"], [])

    def test_food_portions_require_a_confirmable_sales_unit(self):
        from app.products.product_quantity import parse_quantity

        self.assertEqual(parse_quantity("おかず・スープ", "フリーズドライ 味噌汁 20食").quantity, 20)
        self.assertEqual(parse_quantity("栄養補助・お菓子", "保存ようかん 500g").status, "review")
        self.assertEqual(parse_quantity("おかず・スープ", "アルファ米 スープ 非常食セット 20点").status, "review")

    def test_variations_and_price_independence(self):
        rows = [
            water("B000000001", "保存水 7年保存 500ml×24本 軟水", price=2600),
            water("B000000002", "保存水 5年保存 500ml×24本", price=1000),
            water("B000000003", "保存水 5年保存 2L×6本"),
        ]
        result = select_products(rows, ["飲料水"])
        self.assertEqual([row["asin"] for row in result["selected"]], ["B000000001", "B000000002", "B000000003"])
        self.assertEqual(set(result["selected"][0]["variations"]), {"長期保存タイプ", "500ml・大容量セット"})
        self.assertIn("500ml・少量セット", result["summary"]["飲料水"]["missing"])
        rows[0]["price"], rows[1]["price"] = rows[1]["price"], rows[0]["price"]
        self.assertEqual(
            [row["asin"] for row in select_products(rows, ["飲料水"])["selected"]],
            ["B000000001", "B000000002", "B000000003"],
        )

    def test_equal_candidates_use_stable_asin_order(self):
        rows = [water("B000000001"), water("B000000002", price=1)]
        report = select_products(rows, ["飲料水"])
        self.assertEqual([row["asin"] for row in report["selected"]], ["B000000001", "B000000002"])
        reversed_report = select_products(rows[::-1], ["飲料水"])
        self.assertEqual(report["selected"], reversed_report["selected"])

    def test_mandatory_fields_quantity_and_duplicates(self):
        changes = (
            {"price": None}, {"price": -1}, {"price": True}, {"quantity": 0},
            {"quantity": float("nan")}, {"quantity": 2}, {"unit": "本"},
            {"image_url": None}, {"product_url": "https://example.test"},
            {"asin": "INVALID"}, {"status": "review"},
        )
        for change in changes:
            with self.subTest(change=change):
                self.assertFalse(select_products([water(**change)], ["飲料水"])["selected"])
        self.assertFalse(select_products([water(), water()], ["飲料水"])["selected"])

    def test_food_and_toilet_require_explicit_evidence(self):
        food = water(name="非常食 アルファ米 14食セット", quantity=14, item="非常食", unit="食")
        toilet = water("B000000002", "非常用トイレ 60回分 凝固剤と処理袋 15年保存", 60, item="携帯トイレ", unit="回")
        incomplete = water("B000000003", "非常用トイレ 20回分 防臭袋付き", 20, item="携帯トイレ", unit="回")
        report = select_products([food, toilet, incomplete], ["非常食", "携帯トイレ"])
        self.assertEqual(report["selected"][0]["variations"], ["アルファ米・ご飯類"])
        self.assertEqual(report["selected"][1]["variations"], ["標準セット", "長期保存タイプ"])
        self.assertEqual(report["summary"]["携帯トイレ"]["variations"][2]["missing_count"], 1)
        self.assertIn("B000000003", {row["asin"] for row in report["candidates"]})

    def test_food_targets_diversity_and_supplement_exclusion(self):
        item = "非常食"
        def food(asin, name, quantity, price=1600):
            return water(asin, name, quantity, item=item, unit="食", price=price)

        rows = [
            food("B000000001", "非常食 そのまま食べられる保存パン プレーン 6食", 6),
            food("B000000002", "非常食 そのまま食べられる保存パン プレーン 12食", 12),
            food("B000000003", "非常食 保存パン チョコ 8食", 8),
            food("B000000004", "非常食 スープ 6食セット", 6, 1),
            food("B000000005", "非常食 栄養補助 ようかん 6食分", 6, 1),
            food("B000000006", "非常食 レトルトカレー 6食セット", 6, 1),
            food("B000000007", "非常食 レトルトカレー 主食付き 6食セット", 6),
        ]
        scope = {item: tuple(replace(v, minimum=2, target=2) for v in cli.VARIATIONS[item]
                             if v.id in {"food-bread", "food-ready", "food-retort"})}
        report = select_products(rows, [item], scope=scope)
        self.assertEqual([r["asin"] for r in report["selected"]], ["B000000001", "B000000003", "B000000007"])
        self.assertEqual(set(report["selected"][0]["variation_ids"]), {"food-bread", "food-ready"})
        self.assertEqual(report["summary"][item]["variations"][0]["missing_count"], 0)
        self.assertEqual({r["asin"] for r in report["candidates"] if "必要食数には算入しない" in r["review_reason"]},
                         {"B000000004", "B000000005", "B000000006"})
        for n, row in enumerate(rows):
            row["price"] = (n + 1) * 1000
        other = select_products(rows[::-1], [item], scope=scope)
        self.assertEqual([r["asin"] for r in other["selected"]], [r["asin"] for r in report["selected"]])

    def test_food_family_pack_sizes_and_explicit_water_free_meal(self):
        item = "非常食"
        rows = [
            water("B000000001", "非常食セット 2人用 3日分 18食＋おやつ2種 アルファ米 パン", 18, item=item, unit="食"),
            water("B000000002", "非常食セット 3人用 3日分 27食＋おやつ3種 アルファ米 パン", 27, item=item, unit="食"),
            water("B000000003", "非常食 レトルトごはん 水不要 調理不要 12食セット", 12, item=item, unit="食"),
        ]
        report = select_products(rows, [item])
        self.assertEqual({r["asin"] for r in report["selected"]}, {"B000000001", "B000000003"})
        ready = next(r for r in report["selected"] if r["asin"] == "B000000003")
        self.assertIn("food-ready", ready["variation_ids"])

    def test_supplements_are_selected_separately_and_verified_meal_is_counted(self):
        item = "非常食"
        snack = water("B000000001", "長期保存 ようかん 5本入り", None, item=item, unit="食", status="review")
        meal = water(
            "B000000002", "非常食 メーカーのカレーライス 2つセット", 2, item=item, unit="食",
            meal_verification={"kind": "retort", "quantity": 2, "source_url": "https://example.test/spec"},
        )
        report = select_products([snack, meal], [item])
        self.assertEqual([row["asin"] for row in report["selected"]], [meal["asin"]])
        self.assertIn("food-retort", report["selected"][0]["variation_ids"])
        self.assertEqual([row["asin"] for row in report["supplemental_selected"]], [snack["asin"]])
        self.assertIsNone(report["supplemental_selected"][0]["quantity"])
        snapshot = cli.selection_snapshot(report, [snack, meal])
        self.assertEqual([row["asin"] for row in snapshot["selected"]], [meal["asin"]])

    def test_cli_preview_writes_separate_file_without_using_db_or_amazon(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.json"
            output = Path(directory) / "selection.json"
            source.write_text(json.dumps({"products": [water()]}), encoding="utf-8")
            checksum = sha256(source.read_bytes()).digest()
            with (
                patch("sys.argv", ["cli", "--input", str(source), "--select", "--output", str(output)]),
                patch("app.import_amazon_products.scrape_amazon") as fetch,
                patch("app.database.SessionLocal") as db,
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(main(), 0)
                fetch.assert_not_called()
                self.assertFalse(db.mock_calls)
            self.assertEqual(sha256(source.read_bytes()).digest(), checksum)
            selection = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(selection["selected"][0]["asin"], "B000000001")
            self.assertNotIn("name", selection["selected"][0])
            self.assertNotIn("products", selection)

    def test_apply_rejects_stale_inputs_and_uses_saved_asins(self):
        with tempfile.TemporaryDirectory() as directory:
            products = Path(directory) / "products.json"
            selection = Path(directory) / "selection.json"
            cli.save_json(products, {"products": [water()]})
            with (
                patch.object(cli, "PRODUCTS_PATH", products),
                patch.object(cli, "SELECTION_PATH", selection),
                patch.object(cli, "load_dotenv"),
                patch("app.products.product_registration.register_products") as register,
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()),
            ):
                with patch("sys.argv", ["cli", "--select"]):
                    self.assertEqual(main(), 0)
                register.assert_not_called()
                register.return_value = {"registered": [], "conflicts": []}
                with patch("sys.argv", ["cli", "--apply"]):
                    self.assertEqual(main(), 0)
                    self.assertEqual([row["asin"] for row in register.call_args.args[1]], ["B000000001"])
                    register.reset_mock()

                    definitions = cli.VARIATIONS["飲料水"]
                    with patch.dict(cli.VARIATIONS, {"飲料水": (replace(definitions[0], target=definitions[0].target + 1), *definitions[1:])}):
                        self.assertEqual(main(), 1)
                    register.assert_not_called()

                    cli.save_json(products, {"products": [water(price=2700)]})
                    self.assertEqual(main(), 1)
                    register.assert_not_called()


    def test_scoped_apply_uses_canonical_selection_without_updating_other_items(self):
        with tempfile.TemporaryDirectory() as directory:
            products = Path(directory) / "products.json"
            selection = Path(directory) / "selection.json"
            paper = water("B000000002", "トイレットペーパー シングル 12ロール", item="トイレットペーパー", unit="ロール")
            cli.save_json(products, {"products": [water(), paper]})
            with (
                patch.object(cli, "PRODUCTS_PATH", products),
                patch.object(cli, "SELECTION_PATH", selection),
                patch.object(cli, "load_dotenv"),
                patch("app.products.product_registration.register_products") as register,
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()),
            ):
                with patch("sys.argv", ["cli", "--select"]):
                    self.assertEqual(main(), 0)
                canonical = selection.read_bytes()
                with patch("sys.argv", ["cli", "--select", "--item", "トイレットペーパー"]):
                    with self.assertRaises(SystemExit) as error:
                        main()
                    self.assertEqual(error.exception.code, 2)
                self.assertEqual(selection.read_bytes(), canonical)
                register.return_value = {"registered": [], "conflicts": []}
                with patch("sys.argv", ["cli", "--apply", "--item", "トイレットペーパー"]):
                    self.assertEqual(main(), 0)
                self.assertEqual([row["asin"] for row in register.call_args.args[1]], [paper["asin"]])


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(bind=self.engine)
        with self.sessions.begin() as session:
            session.add(Category(id=1, name="備蓄"))
            session.add_all([
                Item(id=1, name="飲料水", unit="L", category_id=1, calculation_type="fixed", fixed_quantity=12),
                Item(id=2, name="非常食", unit="食", category_id=1, calculation_type="fixed", fixed_quantity=12),
            ])
            session.flush()
            session.add_all([
                Product(id=70, item_id=1, name="参照中サンプル", quantity_per_package=12, price=1),
                Product(id=71, item_id=1, name="移行済みサンプル", quantity_per_package=12),
                Product(id=72, item_id=2, name="実商品なしサンプル", quantity_per_package=12),
                Product(id=73, item_id=1, asin="B000000004", name="既存の対象外実商品", quantity_per_package=12),
            ])

    def test_upsert_keeps_id_and_preserves_other_rows(self):
        initial = register_products(self.sessions, [water()], "mock-22")
        product_id = initial["registered"][0]["id"]
        self.assertEqual(initial["registered"][0]["action"], "inserted")
        updated = register_products(self.sessions, [water(price=2500)], "")
        self.assertEqual(updated["registered"][0], {"asin": "B000000001", "id": product_id, "action": "updated"})
        conflict = register_products(self.sessions, [water(item="非常食")], "")
        self.assertEqual(len(conflict["conflicts"]), 1)
        with self.sessions() as session:
            product = session.get(Product, product_id)
            self.assertEqual((product.price, product.item_id, product.product_url), (2500, 1, water()["product_url"]))
            self.assertEqual(len(session.scalars(select(Product).where(Product.asin == product.asin)).all()), 1)
            self.assertTrue(all(session.get(Product, pk).is_active for pk in (70, 71, 72, 73)))

    def test_full_rollback_on_late_failure(self):
        @event.listens_for(self.engine, "before_cursor_execute")
        def fail_second(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith("INSERT INTO products") and "B000000002" in parameters:
                raise IntegrityError(statement, None, ValueError("simulated constraint failure"))

        with self.assertRaises(IntegrityError):
            register_products(self.sessions, [water(), water("B000000002")], "")
        with self.sessions() as session:
            self.assertEqual(len(session.scalars(select(Product)).all()), 4)

    def test_bundle_is_one_product_with_two_independent_food_portions(self):
        from app import calculator
        from app.food_migration import migrate_master

        with self.sessions.begin() as session:
            migrate_master(session, {})
        row = water(item="主食", name="アルファ米とスープ 総合セット", unit="食", quantity=2,
                    food_components={
                        "主食": {"quantity": 2, "evidence": "主食2食と明記"},
                        "おかず・スープ": {"quantity": 3, "evidence": "スープ3食分と明記"},
                    })
        first = register_products(self.sessions, [row], "")["registered"][0]["id"]
        second = register_products(self.sessions, [row], "")["registered"][0]["id"]
        self.assertEqual(first, second)
        with patch.object(calculator, "SessionLocal", self.sessions):
            result = calculator.calculate_supplies(adults=1, children=0, days=2, go_days=1)
        items = {item["name"]: item for item in result["items"]}
        main, sides, snacks = [items[name] for name in ("主食", "おかず・スープ", "栄養補助・お菓子")]
        self.assertEqual([(item["home_required"], item["go_required"]) for item in (main, sides, snacks)],
                         [(6, 3), (4, 1), (2, 1)])
        self.assertEqual(next(option["id"] for option in main["product_options"] if option["id"] == first),
                         sides["product_options"][0]["id"])
        self.assertEqual(sides["product_options"][0]["billing_item_id"], main["id"])
        self.assertEqual(sides["product_options"][0]["quantity_per_package"], 3)

    def test_existing_selected_sample_remains_available_in_calculator(self):
        from app import calculator

        register_products(self.sessions, [water()], "")
        with patch.object(calculator, "SessionLocal", self.sessions):
            result = calculator.calculate_supplies(adults=1, children=0, days=1, selected_products={"1": 70})
        item = next(item for item in result["items"] if item["id"] == 1)
        self.assertEqual(item["product"]["id"], 70)
        self.assertTrue(item["product"]["is_sample"])
        self.assertFalse(item["product"]["selectable"])
        self.assertIn("B000000001", {product["asin"] for product in item["product_options"]})

    def test_refresh_updates_only_known_product_metadata_and_keeps_retired_references(self):
        from datetime import datetime, timezone
        from app import calculator
        from app.products.product_refresh import apply_package, validate_package

        records = register_products(self.sessions, [water(), water(asin="B000000002")], "test-22")["registered"]
        first, second = [record["id"] for record in records]
        observed_at = datetime.now(timezone.utc).isoformat()
        with self.sessions() as session:
            rows = []
            for product_id, outcome in [(first, {"status": "discontinued"}), (second, {
                "status": "available", "price": 1800, "image_url": None,
            })]:
                product = session.get(Product, product_id)
                rows.append({"asin": product.asin, "observed_at": observed_at, "observation": outcome,
                             "before": {field: getattr(product, field)
                                        for field in ("id", "item_id", "price", "image_url", "is_active")}})
        bundle = {"version": 1, "created_at": observed_at, "rows": rows}
        bundle["checksum"] = cli._digest(bundle)
        self.assertEqual(apply_package(self.sessions, validate_package(bundle, cli._digest), check_only=True), 2)
        with self.sessions.begin() as session:
            session.get(Product, second).price = 2500
        with self.assertRaises(ValueError):
            apply_package(self.sessions, rows)
        with self.sessions.begin() as session:
            self.assertTrue(session.get(Product, first).is_active)
            session.get(Product, second).price = 2400
        self.assertEqual(apply_package(self.sessions, rows), 2)
        self.assertEqual(apply_package(self.sessions, rows), 0)
        with self.sessions() as session:
            second_product = session.get(Product, second)
            self.assertEqual(second_product.quantity_per_package, 12)
            self.assertEqual(second_product.price, 1800)
            self.assertEqual(second_product.image_url, rows[1]["before"]["image_url"])
        with patch.object(calculator, "SessionLocal", self.sessions):
            result = calculator.calculate_supplies(adults=1, children=0, days=1, selected_products={"1": first})
        retired = next(item for item in result["items"] if item["id"] == 1)["product"]
        self.assertEqual(retired["id"], first)
        self.assertFalse(retired["selectable"])
        self.assertIsNone(retired["url"])
        rows[1]["observation"]["price"] = 1
        with self.assertRaises(ValueError):
            validate_package(bundle, cli._digest)

    def test_calculator_starts_unselected_and_exposes_real_candidates(self):
        from app import calculator

        register_products(self.sessions, [water()], "")
        with patch.object(calculator, "SessionLocal", self.sessions):
            result = calculator.calculate_supplies(adults=1, children=0, days=1)
        items = {item["id"]: item for item in result["items"]}
        self.assertIsNone(items[1]["product"])
        self.assertEqual(result["total_price"], 0)
        self.assertEqual([option["asin"] for option in items[1]["product_options"] if option["selectable"]], ["B000000004", "B000000001"])
        self.assertEqual(
            {option["id"] for option in items[1]["product_options"] if not option["selectable"]},
            {70, 71},
        )
        self.assertIsNone(items[2]["product"])
        self.assertEqual([option["id"] for option in items[2]["product_options"] if option["selectable"]], [])

    def test_samples_require_migration_and_active_real_product(self):
        with self.sessions.begin() as session:
            self.assertEqual(deactivate_migrated_samples(session, [71, 72]), 0)
        real = register_products(self.sessions, [water()], "")
        real_id = real["registered"][0]["id"]
        with self.sessions.begin() as session:
            self.assertEqual(deactivate_migrated_samples(session, [71, 72, real_id]), 1)
        with self.sessions() as session:
            self.assertTrue(session.get(Product, 70).is_active)
            self.assertFalse(session.get(Product, 71).is_active)
            self.assertTrue(session.get(Product, 72).is_active)
            self.assertTrue(session.get(Product, real_id).is_active)

    def test_seed_rerun_preserves_inactive_sample(self):
        from app import seed

        with patch.object(seed, "SessionLocal", self.sessions), redirect_stdout(io.StringIO()):
            seed.seed_data()
            with self.sessions.begin() as session:
                sample = session.scalar(select(Product).where(Product.name == "保存水 2L×6本"))
                self.assertIsNotNone(sample)
                sample_id = sample.id
                sample.is_active = False
            seed.seed_data()
        with self.sessions() as session:
            self.assertFalse(session.get(Product, sample_id).is_active)
