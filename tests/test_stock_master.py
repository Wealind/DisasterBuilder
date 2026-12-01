import unittest

from app.stock_master import BY_NAME, MASTER, battery_product_spec, battery_rows, management_status, scope_rule, STANDARD_ADDITIONS


class StockMasterTests(unittest.TestCase):
    def test_scope_defaults_and_units(self):
        self.assertEqual(len(MASTER), 73)
        self.assertEqual(len({row.category for row in MASTER}), 13)
        self.assertEqual(len({row.name for row in MASTER}), 73)
        examples = [
            ("トイレットペーパー", "home", 7, 6, "recommended", "ロール"),
            ("トイレットペーパー", "go", 1, 1, "recommended", "ロール"),
            ("ウェットティッシュ", "go", 1, 15, "recommended", "枚"),
            ("ウェットティッシュ", "home", 7, 210, "recommended", "枚"),
            ("給水袋・ポリタンク", "home", 7, 2, "essential", "個"),
            ("おかず・スープ", "home", 7, 42, "essential", "食分"),
            ("おかず・スープ", "go", 1, 3, "essential", "食分"),
            ("ティッシュペーパー", "home", 7, 2, "recommended", "箱"),
            ("ティッシュペーパー", "go", 1, 3, "recommended", "携帯パック"),
        ]
        for name, scope, days, quantity, priority, unit in examples:
            with self.subTest(name=name, scope=scope):
                self.assertEqual(scope_rule(BY_NAME[name], scope, 3, days, 0, 0, {}),
                                 (quantity, "active", priority, unit))

    def test_unconfirmed_and_excluded_are_distinct(self):
        item = BY_NAME["使い捨てカイロ"]
        for settings, expected in [({}, (0, "unset")), ({"winter": False}, (0, "out")),
                                   ({"winter": True}, (42, "active"))]:
            self.assertEqual(scope_rule(item, "home", 3, 7, 0, 0, settings)[:2], expected)
        stove = BY_NAME["カセットコンロ"]
        self.assertEqual(scope_rule(stove, "home", 3, 7, 0, 0, {"cooking": False})[:2], (0, "out"))

    def test_battery_stock_cannot_cover_other_sizes(self):
        config = {
            "targets": {"home": {"単1形": 2, "単3形": 5}},
            "devices": [
                {"scope": "home", "power": "battery", "spec": "単1形", "count": 2, "cells": 2},
                {"scope": "home", "power": "usb", "spec": "単1形", "count": 2, "cells": 2},
            ],
        }
        rows = battery_rows(config, {"単3形": 50}, "home")
        self.assertEqual([(row["required"], row["shortage"]) for row in rows], [(4, 4), (5, 0)])
        self.assertEqual(battery_product_spec("リチウムボタン電池 CR2032"), "ボタン電池:CR2032")
        self.assertIsNone(battery_product_spec("単3形・単4形 詰め合わせ"))

    def test_management_scope_and_retained_inventory(self):
        household = {"infants": 0, "seniors": 0, "pets": 0}
        self.assertEqual(sum(row.legacy_id is not None or row.name in STANDARD_ADDITIONS for row in MASTER), 46)
        lamp = BY_NAME["ヘッドライト"]
        status = management_status(lamp, "home", 99, {"go": ["99"]}, household, {},
                                   "active", "recommended", True)
        self.assertTrue(status["visible"])
        self.assertTrue(status["addable"])
        self.assertFalse(status["managed"])
        self.assertFalse(status["removable"])
        selected = management_status(lamp, "go", 99, {"go": ["99"]}, household, {},
                                     "active", "recommended", False)
        self.assertTrue(selected["managed"])
        self.assertTrue(selected["removable"])
        self.assertFalse(selected["addable"])
        water = management_status(BY_NAME["給水袋・ポリタンク"], "go", 99, {"go": ["99"]},
                                  household, {}, "active", "recommended", False)
        self.assertFalse(water["managed"])

    def test_family_condition_and_mandatory_targets(self):
        household = {"infants": 0, "seniors": 0, "pets": 0}
        diapers = BY_NAME["紙おむつ"]
        for has_stock in (False, True):
            status = management_status(diapers, "home", 33, {}, household, {},
                                       "out", "essential", has_stock)
            self.assertEqual(status["visible"], has_stock)
            self.assertFalse(status["managed"])
        self.assertEqual(scope_rule(BY_NAME["飲料水"], "home", 3, 7, 0, 0,
                                    {"飲料水": {"enabled": False, "home": 0}})[:2], (63, "active"))
        required = management_status(BY_NAME["介護食"], "home", 99, {"home": ["99"]},
                                      {**household, "seniors": 1}, {}, "active", "essential", False)
        self.assertTrue(required["managed"])
        self.assertFalse(required["removable"])

    def test_carry_quantity_units_and_sanitizer_scope(self):
        for count, expected in [(0, 1), (3, 3)]:
            for name in ("懐中電灯", "モバイルバッテリー", "充電ケーブル", "目隠しポンチョ", "タオル",
                         "トイレットペーパー", "緊急連絡先メモ", "現金"):
                self.assertEqual(scope_rule(BY_NAME[name], "go", 4, 2, 0, 0, {},
                                            backpacks=count)[0], expected, name)
            for name, quantity in [("飲料水", 8), ("救急セット", 1), ("携帯ラジオ", 1), ("ポリ袋・ゴミ袋", 5)]:
                self.assertEqual(scope_rule(BY_NAME[name], "go", 4, 2, 0, 0, {},
                                            backpacks=count)[0], quantity, name)

        sanitizer = BY_NAME["手指消毒用品"]
        household = {"infants": 0, "seniors": 0, "pets": 0}
        home = management_status(sanitizer, "home", 11, {}, household, {}, "active", "recommended", False)
        go = management_status(sanitizer, "go", 11, {}, household, {}, "active", "recommended", False)
        self.assertTrue(home["managed"])
        self.assertFalse(go["managed"])
        self.assertTrue(go["addable"])
