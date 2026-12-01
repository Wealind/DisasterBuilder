import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from html import escape
from pathlib import Path
from unittest.mock import Mock, patch

from app.products.amazon_scraper import AmazonBlockedError, parse_search_results
from app.import_amazon_products import collect, main
from app.products.product_variations import VARIATIONS, search_plan
from app.products.product_quantity import parse_quantity, unit_price


def card(asin, title, price="￥2,400"):
    return (
        f'<div data-component-type="s-search-result" data-asin="{asin}">'
        f"<h2><span>{escape(title)}</span></h2>"
        f'<span class="a-price"><span class="a-offscreen">{escape(price)}</span></span>'
        '<img class="s-image" src="https://example.test/image.jpg">'
        '<span data-brand="模擬ブランド"></span></div>'
    )


class QuantityTests(unittest.TestCase):
    def test_durable_items_do_not_count_accessories_or_layers(self):
        self.assertEqual(parse_quantity("毛布", "毛布 厚手 2枚合わせ シングル").quantity, 1)
        self.assertEqual(parse_quantity("ペット用キャリー", "犬用 ハード ペットキャリー 2個車輪付き").quantity, 1)
        self.assertEqual(parse_quantity("カセットコンロ", "コンロガード カセットコンロ 風防リング").status, "excluded")
        self.assertEqual(parse_quantity("ペット用トイレ用品", "デオシート 消臭ラボ トイレシステム本体セット ワイド 犬用").quantity, 1)
        self.assertEqual(parse_quantity("介護用品", "口腔ケアスポンジ スティック軸M 10本【×5セット】").quantity, 5)

    def test_infant_milk_counts_the_set_and_excludes_mixed_packs(self):
        self.assertEqual(parse_quantity("乳児用ミルク", "明治ほほえみ らくらくミルク防災セット15本").quantity, 1)
        self.assertEqual(parse_quantity("乳児用ミルク", "乳児用ミルク セット買い 粉ミルクと液体ミルク 2セット").status, "excluded")

    def test_power_bank_counts_devices_instead_of_ports_and_cells(self):
        self.assertEqual(parse_quantity("モバイルバッテリー", "モバイルバッテリー 10000mAh 2個USB出力ポート 2台同時充電").quantity, 1)
        self.assertEqual(parse_quantity("モバイルバッテリー", "モバイルバッテリー 10000mAh 電池セルを5個搭載 2個セット").quantity, 2)
        self.assertEqual(parse_quantity("モバイルバッテリー", "モバイルバッテリー 10000mAh 充電ドック付き 3個セット").status, "excluded")

    def test_menstrual_assortment_counts_kits_instead_of_pads(self):
        self.assertEqual(parse_quantity("生理用品", "昼夜セット 生理用品 ナプキン計30個セット").quantity, 1)

    def test_battery_packs_keep_device_sizes_separate(self):
        self.assertEqual(parse_quantity("乾電池", "アルカリ乾電池 単3形 10本").quantity, 10)
        self.assertEqual(parse_quantity("乾電池", "単三形 アルカリ乾電池 単3形 10本").quantity, 10)
        self.assertEqual(parse_quantity("乾電池", "アルカリ乾電池 単3形 10本 + 単4形 10本").status, "review")

    def test_wipes_packaging_counts_only_confirmed_contents(self):
        for title, total in [
            ("ウェットティッシュ 100枚入 (× 2)", 200),
            ("ウェットティッシュ 40枚入×5個セット", 200),
            ("ウェットティッシュ 70枚×9パック", 630),
        ]:
            with self.subTest(title=title):
                self.assertEqual(parse_quantity("ウェットティッシュ", title).quantity, total)
        self.assertEqual(
            parse_quantity("ウェットティッシュ", "ウェットティッシュ 43枚入り 2個セット").status,
            "review",
        )
        self.assertEqual(
            parse_quantity("ウェットティッシュ", "液晶画面クリーナー ウェットティッシュ 120枚").status,
            "excluded",
        )
        self.assertEqual(parse_quantity("おしりふき", "赤ちゃん おしりふき 80枚入×12個セット").quantity, 960)
        self.assertEqual(parse_quantity("紙皿", "ペーパープレート 深皿 10枚 (× 2)").quantity, 20)
        self.assertEqual(parse_quantity("カセットガス", "カセットガス 250g 3本 (× 4)").quantity, 12)

    def test_explicit_food_total_with_breakdown(self):
        item = "非常食"
        self.assertEqual(parse_quantity(item, "保存パン 15食セット 3種×各5食").quantity, 15)
        self.assertEqual(parse_quantity(item, "保存パン 12食セット 3種×各5食").status, "review")
        self.assertEqual(parse_quantity(item, "保存パン 3種×各5袋").status, "review")
    def test_success(self):
        examples = (
            ("飲料水", "保存水 500ml×24本", 12),
            ("飲料水", "保存水 2L×6本", 12),
            ("飲料水", "保存水 2L×9本", 18),
            ("飲料水", "保存水 ５００ｍＬ×２４本×２ケース", 24),
            ("飲料水", "保存水 6本×2リットル 合計12L", 12),
            ("飲料水", "保存水 500ミリリットル 24本入り", 12),
            ("飲料水", "保存水 500mL 24本入り×2ケース", 24),
            ("飲料水", "保存水 500mL×24本 5年 500ミリリットル", 12),
            ("飲料水", "保存水 2Lペットボトル×6本入 1ケース", 12),
            ("非常食", "非常食 12食セット", 12),
            ("非常食", "非常食 3日分 3種類 9食セット", 9),
            ("非常食", "アルファ米 ５食入り×２箱 計10食", 10),
            ("携帯トイレ", "非常用トイレ 50回分", 50),
            ("携帯トイレ", "非常用トイレ ５０回用", 50),
            ("携帯トイレ", "簡易トイレ 100回分 凝固剤・処理袋付き", 100),
            ("携帯トイレ", "携帯トイレ 50回分×2セット 合計100回分", 100),
        )
        for item, title, quantity in examples:
            with self.subTest(title=title):
                result = parse_quantity(item, title)
                self.assertEqual((result.status, result.quantity), ("success", quantity))

    def test_review_and_exclusions(self):
        examples = (
            ("飲料水", "保存水 500ml×24本 / 2L×9本", "review"),
            ("飲料水", "保存水 合計10L 2L×6本", "review"),
            ("飲料水", "保存水 500ml×24本 2箱", "review"),
            ("飲料水", "保存水 500ml×24本×2", "review"),
            ("飲料水", "保存水 2L×6本 + 2L×6本", "review"),
            ("飲料水", "長期保存水 7年", "review"),
            ("飲料水", "飲料水用 給水タンク 10L", "excluded"),
            ("非常食", "非常食 3日分 5種類 12袋 100g", "review"),
            ("非常食", "非常食 12食 2ケース", "review"),
            ("非常食", "非常食 6食＋6食", "review"),
            ("非常食", "非常食 4種類×3食", "review"),
            ("非常食", "非常食 3食目におすすめ", "review"),
            ("非常食", "犬用 非常食 12食セット", "excluded"),
            ("携帯トイレ", "非常用トイレ 50回分 凝固剤のみ", "excluded"),
            ("携帯トイレ", "簡易トイレ 50回分 処理袋", "review"),
            ("携帯トイレ", "簡易トイレ 50回分 凝固剤・処理袋10枚", "review"),
            ("携帯トイレ", "簡易トイレ 便座のみ", "excluded"),
            ("携帯トイレ", "災害用トイレ セット", "review"),
        )
        for item, title, status in examples:
            with self.subTest(title=title):
                result = parse_quantity(item, title)
                self.assertEqual((result.status, result.quantity), (status, None))
                self.assertTrue(result.reason)


class ScraperTests(unittest.TestCase):
    def test_search_page_limit_and_fields(self):
        html = "".join(card(f"B{i:09}", "保存水 2L×6本") for i in range(32))
        products = parse_search_results(html, associate_tag="test-22")
        self.assertEqual(len(products), 30)
        self.assertEqual(products[-1].asin, "B000000029")
        product = products[0]
        self.assertEqual(product.price, 2400)
        self.assertEqual(product.product_url, "https://www.amazon.co.jp/dp/B000000000?tag=test-22")
        self.assertEqual(product.image_url, "https://example.test/image.jpg")
        self.assertEqual(product.brand, "模擬ブランド")

    def test_unavailable_price(self):
        for price in ("", "在庫切れ", "￥2,400～￥3,000", "￥0", "$24"):
            with self.subTest(price=price):
                self.assertIsNone(parse_search_results(card("B000000001", "保存水", price))[0].price)

    def test_access_restrictions(self):
        for status in (403, 429, 503):
            with self.subTest(status=status), self.assertRaises(AmazonBlockedError):
                parse_search_results("", status=status)
        for html in (
            '<form action="/errors/validateCaptcha"></form>',
            "<title>Robot Check</title>",
            "<p>ご迷惑をおかけしています</p>",
        ):
            with self.subTest(html=html), self.assertRaises(AmazonBlockedError):
                parse_search_results(html)


class ImportTests(unittest.TestCase):
    def test_pilot_items_with_simulated_pages(self):
        pages = (
            card("B000000001", "保存水 500ml×24本")
            + card("B000000001", "保存水 500ml×24本")
            + card("B000000002", "保存水 7年"),
            card("B000000001", "保存水 500ml×24本")
            + card("B000000003", "給水タンク 10L"),
            card("B000000004", "非常食 9食セット", ""),
            card("B000000005", "非常食 3日分 5種類 12袋"),
            card("B000000006", "携帯トイレ 50回分"),
            card("B000000007", "簡易トイレ 50回分 処理袋"),
        )
        fetch = Mock(side_effect=[parse_search_results(html) for html in pages])
        sleep = Mock()
        scope = {item: VARIATIONS[item][:2] for item in ("飲料水", "非常食", "携帯トイレ")}
        report = collect(list(scope), fetch, scope=scope, sleep=sleep)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [60] * 5)
        self.assertEqual(report["summary"], {
            "飲料水": dict(fetched=5, duplicates=2, success=1, review=1, excluded=1, success_rate_percent=33.33),
            "非常食": dict(fetched=2, duplicates=0, success=1, review=1, excluded=0, success_rate_percent=50),
            "携帯トイレ": dict(fetched=2, duplicates=0, success=1, review=1, excluded=0, success_rate_percent=50),
        })
        self.assertNotIn("unit_price", report["products"][0])
        water = report["products"][0]
        self.assertEqual(unit_price(water["price"], water["quantity"]), 200)
        food = report["products"][3]
        self.assertIsNone(food["price"])
        self.assertEqual(food["status"], "success")
        self.assertEqual(food["latest_price_status"], "missing")

    def test_expansion_items_with_simulated_pages(self):
        titles = {
            "懐中電灯": ("USB充電式 懐中電灯 2個入り 乾電池3個付属", "USB充電式 懐中電灯 単四電池3個付属"),
            "アルミブランケット": ("静音 アルミブランケット 2枚入り", "静音 アルミブランケット"),
            "防災リュック": ("撥水 防災リュック単品 ポケット3個", "撥水 防災リュック ポケット3個"),
        }
        for item, (included, rejected) in titles.items():
            with self.subTest(item=item):
                pages = parse_search_results(card("B000000001", included) + card("B000000002", rejected))
                scope = {item: VARIATIONS[item]}
                report = collect([item], lambda _: pages, scope=scope, sleep=Mock())
                selected = report["selection"]["selected"]
                self.assertEqual([row["asin"] for row in selected], ["B000000001"])
                self.assertEqual(selected[0]["quantity"], 1 if item == "防災リュック" else 2)

    def test_cli_saves_partial_report_and_stops_on_block(self):
        products = parse_search_results(card("B000000001", "保存水 2L×6本"))
        fetch = Mock(side_effect=[products, AmazonBlockedError("HTTP 429")])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            stdout = io.StringIO()
            with (
                patch("sys.argv", ["import_amazon_products", "--output", str(output)]),
                patch("app.import_amazon_products.scrape_amazon", fetch),
                patch("app.import_amazon_products.load_dotenv"),
                patch("app.import_amazon_products.PRODUCTS_PATH", Path(directory) / "products.json"),
                patch("app.import_amazon_products.SEARCH_INTERVAL", 0),
                redirect_stdout(stdout),
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(main(), 1)
            report = json.loads(output.read_text(encoding="utf-8"))
        console = json.loads(stdout.getvalue())
        self.assertEqual(report["interruption"], console["interruption"])
        self.assertIn("selection", console)
        self.assertNotIn("selection", report)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(report["interruption"]["keyword"], search_plan(VARIATIONS)[1]["keyword"])
        self.assertEqual(len(report["products"]), 1)
        self.assertEqual(report["summary"]["非常食"]["fetched"], 0)
