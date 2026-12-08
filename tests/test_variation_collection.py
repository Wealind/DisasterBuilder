import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from app.products.amazon_scraper import AmazonBlockedError, AmazonProduct, canonical_product_url, parse_product_observation
from app import import_amazon_products as cli
from app.import_amazon_products import collect, load_products, main, plan_selection
from app.products.product_variations import VARIATIONS, search_plan


def product(asin, name, price=2400):
    return AmazonProduct(asin, name, price, "https://example.test/image.jpg", canonical_product_url(asin), None)


def scope_for(item, *ids):
    return {item: tuple(v for v in VARIATIONS[item] if v.id in ids)}


class VariationCollectionTests(unittest.TestCase):
    def test_refresh_publish_runs_remote_apply_only_after_transfer(self):
        from subprocess import CalledProcessError
        from app.products.product_refresh import notify, publish_package

        with patch.dict(os.environ, {
            "PRODUCT_REFRESH_SSH_TARGET": "deploy@production",
            "PRODUCT_REFRESH_REMOTE_ROOT": "/srv/disaster-builder",
            "PRODUCT_REFRESH_ALERT_WEBHOOK": "https://example.test/notification",
            "PRODUCT_REFRESH_IAP_PORT": "",
        }):
            with patch("app.products.product_refresh.subprocess.run") as command:
                command.side_effect = [None, CalledProcessError(1, "scp")]
                with self.assertRaises(CalledProcessError):
                    publish_package(Path("refresh.json"))
                self.assertEqual(command.call_count, 2)
                command.reset_mock(side_effect=True)
                publish_package(Path("refresh.json"))
                self.assertEqual(command.call_count, 3)
                self.assertIn("--refresh-check", command.call_args.args[0][-1])
                self.assertIn("--refresh-apply", command.call_args.args[0][-1])
            with patch("app.products.product_refresh.urlopen") as request:
                request.return_value.__enter__.return_value.status = 204
                self.assertEqual(notify({"status": "failed", "mode": "collect"}), "sent")
                self.assertEqual(request.call_args.args[0].get_method(), "POST")

    def test_iap_refresh_streams_only_to_the_verified_production_host(self):
        from app.products.product_refresh import publish_package

        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "PRODUCT_REFRESH_SSH_TARGET": "mybuildia-server",
            "PRODUCT_REFRESH_REMOTE_ROOT": "/opt/mybuildia/disaster-builder/current",
            "PRODUCT_REFRESH_IAP_PORT": "22024",
        }), patch("app.products.product_refresh.subprocess.run") as run:
            package = Path(directory) / "refresh.json"
            package.write_bytes(b'{"example":true}')
            run.side_effect = lambda command, *, stdin, check: self.assertEqual(stdin.read(), package.read_bytes())
            publish_package(package)
            self.assertEqual(run.call_args.args[0][-4:], [
                "-p", "22024", "mybuildia-server", "sudo -n /usr/local/sbin/disaster-product-refresh",
            ])
            self.assertIn("StrictHostKeyChecking=yes", run.call_args.args[0])
            with patch.dict(os.environ, {"PRODUCT_REFRESH_SSH_TARGET": "other-server"}):
                with self.assertRaises(ValueError):
                    publish_package(package)
            self.assertEqual(run.call_count, 1)

    def test_product_detail_distinguishes_temporary_errors_and_explicit_discontinuation(self):
        asin = "B000000001"
        url = canonical_product_url(asin)
        prefix = f'<h1 id="productTitle">商品</h1><input id="ASIN" value="{asin}">'
        unavailable = '<div id="availability">現在お取り扱いできません。</div>'
        discontinued = '<div id="availability">この商品は販売を終了しました。</div>'
        self.assertEqual(parse_product_observation(prefix + unavailable, asin, status=200, url=url)["status"], "unavailable")
        self.assertEqual(parse_product_observation(prefix + discontinued, asin, status=200, url=url)["status"], "discontinued")
        self.assertEqual(parse_product_observation(prefix + discontinued, asin, status=404, url=url)["status"], "retryable")
        self.assertEqual(parse_product_observation(discontinued, asin, status=200, url=url)["status"], "retryable")
        with self.assertRaises(AmazonBlockedError):
            parse_product_observation("", asin, status=429, url=url)
        fields = """
            <button id="add-to-cart-button"></button>
            <div id="corePrice_feature_div"><span class="a-price"><span class="a-offscreen">￥1,234</span></span></div>
            <img id="landingImage" src="https://m.media-amazon.com/images/I/test.jpg">
        """
        self.assertEqual(parse_product_observation(prefix + fields, asin, status=200, url=url),
                         {"status": "available", "price": 1234, "image_url": "https://m.media-amazon.com/images/I/test.jpg"})

    def test_reobservation_keeps_verified_food_sale_quantity_and_updates_price(self):
        item = "栄養補助・お菓子"
        asin = "B000000002"
        name = "バランスオンminiケーキ 20個 栄養ぎゅっと1食分"
        existing = {
            "asin": asin, "name": name, "item": item, "quantity": 20, "unit": "食分",
            "status": "success", "price": 1000, "observed_at": "2026-01-01T00:00:00+00:00",
            "price_observed_at": "2026-01-01T00:00:00+00:00",
            "food_components": {item: {"quantity": 20, "evidence": "販売単位20個"}},
        }
        report = collect([item], Mock(return_value=[product(asin, name, 1200)]),
                         searches=search_plan({item: VARIATIONS[item][:1]}), existing=[existing])
        row = report["products"][0]
        self.assertEqual(row["quantity"], 20)
        self.assertEqual(row["food_components"], existing["food_components"])
        self.assertEqual(row["price"], 1200)

    def test_collection_uses_definitions_but_fit_comes_from_title(self):
        scope = scope_for("飲料水", "water-long-life", "water-500ml-small")
        row = product("B000000001", "保存水 7年保存 500ml×24本")
        fetch = Mock(return_value=[row])
        report = collect(list(scope), fetch, scope=scope, sleep=Mock())
        searches = search_plan(scope)
        self.assertEqual([call.args[0] for call in fetch.call_args_list], [s["keyword"] for s in searches])
        self.assertEqual(len(report["products"]), 1)
        self.assertEqual(report["products"][0]["sources"], searches)
        self.assertEqual(report["summary"]["飲料水"]["duplicates"], 1)
        representative = report["selection"]["selected"][0]
        self.assertEqual(representative["variation_ids"], ["water-long-life", "water-500ml-bulk"])
        self.assertEqual(report["selection"]["search_plan"], [searches[1]])
        self.assertEqual(report["selection"]["summary"]["飲料水"]["variations"][1]["candidates"], [])

    def test_new_food_and_toilet_traits_require_explicit_evidence(self):
        food_scope = scope_for("非常食", "food-bread", "food-ready", "food-assorted", "food-long-life")
        foods = [
            product("B000000001", "保存パン 12食分 そのまま食べられる"),
            product("B000000002", "非常食 4人用 3日分 アルファ米 24食"),
            product("B000000003", "非常食 4人用 3日分 36袋"),
            product("B000000004", "非常食 アルファ米 12食セット 最長10年保存 調理不要 水が必要"),
        ]
        report = collect(list(food_scope), Mock(return_value=foods), scope=food_scope,
                         searches=search_plan(food_scope)[:1], sleep=Mock())
        selected = report["selection"]["selected"]
        self.assertEqual([(r["asin"], r["variation_ids"]) for r in selected],
                         [("B000000001", ["food-bread", "food-ready"])])
        self.assertEqual(report["selection"]["planned_search_count"], 4)

        toilet_scope = scope_for("携帯トイレ", "toilet-individual", "toilet-small")
        toilets = [
            product("B000000005", "携帯トイレ 10回分 1回分ずつ個包装 凝固剤・汚物袋セット"),
            product("B000000006", "携帯トイレ 10回分 1回分ずつ個包装 凝固剤のみ"),
            product("B000000007", "携帯トイレ 10回分 凝固剤を1回分ずつ個包装 汚物袋付き"),
        ]
        report = collect(list(toilet_scope), Mock(return_value=toilets), scope=toilet_scope,
                         searches=search_plan(toilet_scope)[:1], sleep=Mock())
        self.assertEqual(
            [r["variation_ids"] for r in report["selection"]["selected"]],
            [["toilet-individual", "toilet-small"]],
        )
        self.assertEqual(report["selection"]["planned_search_count"], 0)
        individual = report["selection"]["summary"]["携帯トイレ"]["variations"][0]
        self.assertEqual([r["asin"] for r in individual["candidates"]], ["B000000005"])

    def test_cli_reuses_both_reports_and_saves_data_when_blocked(self):
        water_scope = scope_for("飲料水", "water-car")
        reused = product("B000000001", "車で保管 保存水 5年保存 アルミパウチ 550ml×10本")
        raw = collect(list(water_scope), Mock(return_value=[reused]), scope=water_scope)
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "raw.json"
            previous = Path(directory) / "previous.json"
            output = Path(directory) / "plan.json"
            source.write_text(json.dumps(raw), encoding="utf-8")
            previous.write_text(json.dumps({"selected": raw["selection"]["selected"], "candidates": []}), encoding="utf-8")
            originals = source.read_bytes(), previous.read_bytes()
            common = ["cli", "--item", "飲料水", "--input", str(source), "--input", str(previous), "--output", str(output)]
            with (
                patch("app.import_amazon_products.scrape_amazon") as fetch,
                patch("app.import_amazon_products.SEARCH_INTERVAL", 0),
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()),
            ):
                plan_stdout = io.StringIO()
                with patch("sys.argv", [*common[:-2], "--plan"]), redirect_stdout(plan_stdout):
                    self.assertEqual(main(), 0)
                fetch.assert_not_called()
                self.assertFalse(output.exists())
                plan = json.loads(plan_stdout.getvalue())
                self.assertEqual(plan["planned_search_count"], 5)
                self.assertNotIn("water-car", [s["variation_id"] for s in plan["search_plan"]])
                self.assertEqual(len(load_products([source, previous])), 1)

                fresh = product("B000000002", "保存水 10年保存 500ml×6本")
                fetch.side_effect = [[fresh], AmazonBlockedError("HTTP 503")]
                with patch("sys.argv", [*common, "--missing-only"]):
                    self.assertEqual(main(), 1)
            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(result["requested_searches"], plan["search_plan"])
            self.assertEqual(result["completed_searches"], plan["search_plan"][:1])
            self.assertEqual(result["interruption"]["variation_id"], plan["search_plan"][1]["variation_id"])
            self.assertEqual(result["pending_searches"], plan["search_plan"][2:])
            self.assertEqual({row["asin"] for row in result["products"]}, {reused.asin, fresh.asin})
            self.assertEqual((source.read_bytes(), previous.read_bytes()), originals)

    def test_fully_covered_scope_makes_no_requests(self):
        scope = scope_for("飲料水", "water-500ml-small")
        fetch = Mock(return_value=[product("B000000001", "保存水 5年保存 500ml×6本")])
        original = collect(list(scope), fetch, scope=scope)
        plan = plan_selection(original["products"], list(scope), scope)
        fetch.reset_mock()
        result = collect(list(scope), fetch, scope=scope, searches=plan["search_plan"], existing=original["products"])
        fetch.assert_not_called()
        self.assertEqual(result["selection"]["planned_search_count"], 0)
        self.assertEqual(len(result["products"]), 1)

    def test_new_observations_update_price_and_preserve_missing_fields(self):
        scope = scope_for("飲料水", "water-500ml-small")
        asin = "B000000001"
        title = "保存水 5年保存 500ml×6本"
        original = product(asin, title, 2400)
        updated = AmazonProduct(asin, title, 2700, None, original.product_url, None)
        missing = AmazonProduct(asin, "", None, None, original.product_url, None)
        times = [f"2026-11-28T01:0{i}:00+00:00" for i in range(3)]
        existing = []
        for observation, timestamp in zip((original, updated, missing), times):
            with patch.object(cli, "now", return_value=timestamp):
                existing = collect(list(scope), Mock(return_value=[observation]), scope=scope, existing=existing)["products"]
        self.assertEqual(len(existing), 1)
        row = existing[0]
        self.assertEqual(row["price"], 2700)
        self.assertEqual(row["price_observed_at"], "2026-11-28T01:01:00.000000+00:00")
        self.assertEqual(row["observed_at"], "2026-11-28T01:02:00.000000+00:00")
        self.assertEqual(row["latest_price_status"], "missing")
        self.assertEqual(row["availability"], "unknown")
        self.assertEqual((row["name"], row["quantity"], row["image_url"]), (title, 3, original.image_url))
        self.assertEqual(len(row["sources"]), 1)

    def test_atomic_save_keeps_original_when_replace_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "products.json"
            cli.save_json(path, {"products": []})
            original = path.read_bytes()
            with patch.object(cli.os, "replace", side_effect=OSError("simulated replacement failure")):
                with self.assertRaises(OSError):
                    cli.save_json(path, {"products": [{"asin": "B000000001"}]})
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_standard_paths_and_read_only_plan_from_another_directory(self):
        self.assertEqual(cli.PRODUCTS_PATH, cli.ROOT / "data" / "amazon" / "products.json")
        self.assertEqual(cli.SELECTION_PATH, cli.ROOT / "data" / "amazon" / "selection.json")
        if not cli.PRODUCTS_PATH.exists():
            self.skipTest("Local Amazon catalog has not been provisioned")
        before = cli.PRODUCTS_PATH.read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-m", "app.import_amazon_products", "--plan"],
                cwd=directory,
                env={**os.environ, "PYTHONPATH": str(cli.ROOT), "PYTHONIOENCODING": "utf-8"},
                capture_output=True,
                encoding="utf-8",
                check=True,
            )
            self.assertEqual(list(Path(directory).iterdir()), [])
        self.assertEqual(json.loads(result.stdout)["mode"], "search_plan")
        self.assertEqual(cli.PRODUCTS_PATH.read_bytes(), before)

    def test_archived_catalog_retains_water_choices_under_new_policy(self):
        archive = cli.DATA_DIR / "archive"
        previous_path = archive / "amazon_variation_selection_existing_20261128.json"
        if not previous_path.exists() or not cli.PRODUCTS_PATH.exists():
            self.skipTest("Migration artifacts are local")
        previous = cli.read_json(previous_path)
        raw_path = archive / "amazon_products_20261128.json"
        rows = load_products([raw_path, previous_path])
        self.assertEqual(len(rows), 142)
        self.assertTrue(all(row["observed_at"] is None and row["price_observed_at"] is None for row in rows))
        previous_water = {(r["asin"], r["quantity"], r["unit"]) for r in previous["selected"] if r["item"] == "飲料水"}
        report = plan_selection(rows, list(VARIATIONS), VARIATIONS, retain_asins={asin for asin, _, _ in previous_water})
        selected_water = {(r["asin"], r["quantity"], r["unit"]) for r in report["selected"] if r["item"] == "飲料水"}
        self.assertLess(previous_water, selected_water)
