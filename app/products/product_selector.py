import re
from collections import Counter
from decimal import Decimal
from math import isfinite
from urllib.parse import urlsplit

from app.products.product_quantity import FOOD_TYPES, food_types, food_product_kind, PER_USE_PACKAGING, UNITS, explicit_counts, food_count_title, litres, normalize_title, parse_quantity, unit_price
from app.products.product_variations import EXPANSION_PRODUCTS, VARIATIONS


def _url(value):
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value)
        return parts if parts.scheme == "https" and parts.hostname and not parts.username and not parts.password else None
    except ValueError:
        return None


def _validate(row, item, *, requires_meals=True):
    if row.get("availability") == "discontinued":
        return "販売終了"
    if requires_meals and row.get("status") != "success":
        return "数量解析の確認が必要" if row.get("status") == "review" else "数量解析で対象外"
    asin, name = row.get("asin"), row.get("name")
    if not isinstance(asin, str) or not re.fullmatch(r"[A-Z0-9]{10}", asin):
        return "ASINが不正"
    if not isinstance(name, str) or not name.strip() or len(name) > 200:
        return "商品名が未取得またはDBの文字数上限超過"
    quantity = row.get("quantity")
    if requires_meals and (type(quantity) not in (int, float) or not 0 < quantity <= 1e9 or not isfinite(quantity) or row.get("unit") != UNITS[item]):
        return "数量または管理単位が不正"
    price = row.get("price")
    if type(price) is not int or not 0 < price <= 2_147_483_647:
        return "価格が未取得または不正"
    product_url = _url(row.get("product_url"))
    if not product_url or product_url.hostname != "www.amazon.co.jp" or product_url.path.rstrip("/") != f"/dp/{asin}":
        return "ASINに対応する商品URLが不正"
    if not _url(row.get("image_url")) or len(row["image_url"]) > 2000:
        return "画像URLが未取得または不正"
    return None


def _water(title, quantity):
    # 容量と入り数が連続している販売単位を、元の解析結果と独立して確認する。
    packs = set()
    for match in re.finditer(
        r"(?<![\d.])(\d+(?:\.\d+)?)\s*(ml|l)(?:ペットボトル)?(?:\s*[×x]\s*|\s+)(\d+)\s*本(?:入(?:り)?)?(?:\s*[×x]\s*(\d+)\s*(?:ケース|箱))?",
        title,
    ):
        volume = litres(match[1], match[2])
        packs.add((volume, int(match[3]) * int(match[4] or 1)))
    if len(packs) != 1:
        return "タイトルから販売単位の容量と本数を一意に確認できない"
    volume, count = packs.pop()
    if volume * count != Decimal(str(quantity)):
        return "タイトルの容量×本数が解析数量と一致しない"
    if not re.search(r"保存水|備蓄水|\d+年保存", title):
        return "タイトルで備蓄用・長期保存の記載を確認できない"
    years = max(
        (int(first or second) for first, second in re.findall(
            r"(\d+)\s*年(?:間)?\s*保存|保存期間\s*(\d+)\s*年", title
        )),
        default=0,
    )
    if not years:
        match = re.search(r"保存水\s*(\d+)\s*年|(\d+)\s*年\s*\(製造から\)", title)
        years = int(match[1] or match[2]) if match else 0
    features = {"一本あたりL": float(volume), "本数": count, "合計L": quantity}
    if re.search(r"車で保管|車内保管|車載(?:用|対応)", title):
        features["車内保管"] = True
    if years:
        features["保存年数"] = years
    for word in ("軟水", "純水", "ラベルレス", "パウチ", "ミルク作り"):
        if word in title:
            features[word] = True
    return features


def _supplement(title):
    if re.search(r"非常食\s*セット|(?:主食|ご飯|ごはん|ライス)(?:付き|付属)|アルファ米|おにぎり|おかゆ|炊き込みご飯|カレーライス|レスキューフーズ\s*(?:一|1)食ボックス", title):
        return None
    if re.search(r"お菓子|えいようかん|ようかん|ビスケット|クラッカー|カンパン|乾パン|栄養補助|栄養調整|カロリーメイト|満腹バー", title):
        return "栄養補助食品・お菓子"
    if re.search(r"スープ|汁物|味噌汁|みそ汁", title):
        return "スープ・汁物"
    if re.search(r"おかず|惣菜|カレー(?!ピラフ|うどん)|おでん|やきとり", title):
        return "レトルト・おかず類"
    return None


def _food(title, quantity, verification=None):
    verified_kind = None
    if isinstance(verification, dict) and _url(verification.get("source_url")) and verification.get("quantity") == quantity:
        verified_kind = verification.get("kind")
    count_title = food_count_title(title)
    counts = explicit_counts(count_title, r"食(?:分)?(?!目|品|材)")
    if (counts != {quantity} and verified_kind not in {"retort", "soup", "long-life"}) or re.search(r"最大\s*\d+食|\d+\s*種\s*[×x]", count_title):
        return "食数が上限表記、競合表記、または種類別の内訳と区別できない"
    rice = bool(re.search(r"アルファ(?:化)?米|α化米|安心米|ごはん|ご飯|白米|おにぎり|おかゆ", title))
    bread = bool(re.search(r"(?<!フライ)パン|ブレッド", title))
    pasta = bool(re.search(r"パスタ|うどん", title))
    main_included = bool(re.search(r"(?:主食|ご飯|ごはん|ライス)(?:付き|付属)|(?:主食|ご飯|ごはん|ライス)と(?:惣菜|おかず|カレー|スープ)", title))
    soup = bool(re.search(r"スープ|汁物|味噌汁|みそ汁", title))
    paired_soup = bool(re.search(r"(?:ご飯|ごはん|おにぎり|アルファ米)[^+＋]{0,25}\d+\s*食\s*[+＋][^+＋]{0,24}スープ", title))
    main_included = main_included or paired_soup or verified_kind in {"retort", "soup", "long-life"}
    snacks = bool(re.search(r"おやつ|お菓子|えいようかん|スナック|ビスケット|クラッカー|栄養補助|栄養調整|カロリーメイト|満腹バー|ようかん", title))
    dishes = bool(re.search(r"惣菜|おかず|カレー(?!ピラフ|うどん)|おでん|やきとり", title))
    if re.search(r"レトルトパン", title) and not re.search(r"(?:ご飯|ごはん|アルファ米|おにぎり)(?:と|入り|付き)|(?:ご飯|ごはん)\s*[・+＋]", title):
        rice = False
    if not (rice or bread or pasta or main_included):
        return "食数が明記されていても、主食や食事の内容を確認できない"
    assorted = (bread and (rice or pasta)) or (main_included and not (soup or verified_kind))
    if (dishes or soup or snacks) and not main_included:
        # 加算された補助品は、タイトルで別枠と明示された場合だけ主食数から分離できる。
        if not re.search(r"[+＋]\s*(?:おやつ|お菓子|(?:カゴメ\s*)?[^+＋]{0,12}スープ)", title):
            return "補助食品、または主食と補助品の食数の内訳が不明"
    ready = bool(re.search(r"そのまま\s*(?:で\s*)?食べ(?:られる|れる|る)|水もお湯も不要|水・加熱不要", title)
                 or ("水不要" in title and re.search(r"調理不要|加熱不要", title))
                 or (bread and not assorted and "水不要" in title))
    ready = ready and not re.search(r"そのまま\s*(?:で\s*)?食べ(?:られない|ない)|(?:水|お湯)(?:を|が)必要|(?:水|お湯)を(?:注|入|加)|加熱して|解凍して|お湯で", title)
    if "炊き出し" in title:
        return "炊き出し用の大口形態で家庭向けの小分けを確認できない"
    features = {"食数": quantity}
    for label, present in (
        ("ご飯類", rice), ("パン", bread), ("パスタ・うどん", pasta), ("調理不要の表記", ready),
        ("アルファ米", re.search(r"アルファ(?:化)?米|α化米|安心米", title)),
        ("総合セット", assorted), ("レトルト・おかずの食事", verified_kind == "retort" or (main_included and not soup and (dishes or "レトルト" in title))),
        ("汁物付きの食事", verified_kind == "soup" or (main_included and soup)),
        ("携行向けの記載", re.search(r"持ち出し|携帯|個包装|コンパクト|パウチ", title)),
        ("加水・湯の記載", re.search(r"お湯で|水を(?:注|入|加)|加水が必要", title)),
    ):
        if present:
            features[label] = True
    for label, pattern in (("人数", r"(\d+)人(?:用|\s*\d+日分)"), ("日数", r"(\d+)日分"), ("保存年数", r"(\d+)年(?:間)?(?:長期)?保存")):
        matches = set(map(int, re.findall(pattern, title)))
        if label == "日数" and assorted and len(matches) > 1:
            return "セットの対象日数の表記が一致しない"
        if len(matches) == 1:
            features[label] = matches.pop()
    if re.search(r"(?:最長|最大)\s*\d+年", title) or (
        features.get("総合セット")
        and not re.search(r"全(?:品|商品|食品).{0,5}\d+年(?:長期)?保存", title)
    ):
        features.pop("保存年数", None)
    if verified_kind:
        features["仕様確認元"] = verification["source_url"]
        if type(verification.get("shelf_years")) is int:
            features["保存年数"] = verification["shelf_years"]
        if verification.get("standard_servings"):
            features["メーカー標準食数（目安）"] = quantity
    for label, pattern in (
        ("メーカー等", r"尾西食品|アイリスオーヤマ|アルファー食品|サタケ|アスト|東和食彩|岸田産業|グリーンケミー|ラピタ|triem|石井食品"),
        ("味・食材", r"白飯|白米|五目|わかめ|鮭|チキン|カレー|トマト|コーン|プレーン|チョコ|いちご|メープル|炊き込み|リゾット|ピラフ|しじみ"),
    ):
        values = sorted(set(re.findall(pattern, title)))
        if values:
            features[label] = "・".join(values)
    return features


def _toilet(title, quantity):
    count_title = PER_USE_PACKAGING.sub(" ", title)
    if explicit_counts(count_title, r"回\s*(?:分|用|セット)") != {quantity}:
        return "使用回数を一意に確認できない"
    if "凝固剤" not in title or not re.search(r"汚物袋|処理袋|排便袋|便袋", title):
        return "凝固剤と汚物処理用の袋の両方を確認できない"
    if re.search(r"(?:凝固剤|袋|便座)\s*(?:のみ|別売|単品)", title):
        return "セットに必要な用品が揃っていない"
    for count in re.findall(r"(?:汚物袋|処理袋|排便袋|便袋)\s*[:：]?\s*(\d+)\s*枚", title):
        if int(count) < quantity:
            return "使用回数に対して処理袋が不足"
    features = {"使用回数": quantity, "凝固剤": True, "汚物処理用の袋": True}
    if any(
        not re.search(r"(?:凝固剤|処理袋|汚物袋)(?:は|を|が|の)?\s*$", title[:match.start()])
        for match in PER_USE_PACKAGING.finditer(title)
    ):
        features["個包装"] = True
    for word in ("便座カバー", "防臭袋"):
        if word in title:
            features[word] = True
    match = re.search(r"(\d+)\s*年(?:間)?\s*(?:長期)?保存", title)
    if match:
        features["保存年数"] = int(match[1])
    return features


CLASSIFIERS = {"飲料水": _water, "非常食": _food, "携帯トイレ": _toilet}


_MAKERS_WITH_PRODUCT_SPECS = {
    "抱っこひも": r"ergobaby|エルゴベビー|ベビービョルン|babybj[oö]rn|アップリカ|aprica|napnap|ナップナップ|コンビ|nuna|ヌナ",
    "ポータブル電源": r"anker|ecoflow|エコフロー|jackery|ジャクリ|bluetti|dabbsson|ダブソン|jvc|ugreen",
}


def title_features(item, title, row):
    features = {"title": title}
    if item in FOOD_TYPES:
        evidence = row.get("food_components", {}).get(item, {}).get("evidence", "")
        features["食品の種類"] = tuple(food_types(item, title + " " + evidence) or (["その他の主食"] if item == "主食" else []))
        features["販売形態"] = food_product_kind(title, len(row.get("food_components", {})))
    patterns = {
        "容量・出力": r"(?<![a-z\d.])\d+(?:\.\d+)?\s*(?:mah|ml|l|kw|w|lm)(?![a-z])",
        "寸法・長さ": r"(?<![a-z\d.])\d+(?:\.\d+)?\s*(?:cm|mm|m)(?![a-z])",
        "重さ・対応体重": r"(?<![a-z\d.])\d+(?:\.\d+)?\s*(?:kg|g)(?![a-z])",
        "サイズ・規格": r"単[一二三四1234](?:形|型|電池)|新生児|ビッグ|(?<![a-z])(?:ss|s|m|l|ll)\s*サイズ",
        "機能": r"mfi|usb pd|調光|防水|防滴|防炎|静音|反射材|安全装置|個包装|羽つき|羽なし",
    }
    for label, pattern in patterns.items():
        evidence = list(dict.fromkeys(re.findall(pattern, title)))
        if evidence:
            features[label] = "・".join(evidence[:4])
    brand = row.get("brand")
    if not brand and item in _MAKERS_WITH_PRODUCT_SPECS:
        manufacturer = re.search(_MAKERS_WITH_PRODUCT_SPECS[item], title)
        brand = manufacturer[0] if manufacturer else None
    if item == "モバイルバッテリー" and not brand:
        manufacturer = re.search(
            r"(?:^|[\s】\[])(anker|エレコム|belkin|サンワ(?:ダイレクト)?|cheero|cio|ugreen|buffalo|バッファロー|aukey|xiaomi|エアージェイ|オウルテック)(?=\s|$)",
            title,
        )
        brand = manufacturer[1] if manufacturer else None
    if brand:
        features["メーカー表記"] = brand
    if item in {"ラップ", "ウェットティッシュ", "生理用品", "乾電池", "紙皿", "トイレットペーパー", "おしりふき"}:
        features["入り数"] = row["quantity"]
    return features


def product_specifications(item, name, quantity):
    if item not in VARIATIONS:
        return []
    title = normalize_title(name)
    details = title_features(item, title, {"quantity": quantity})
    features = details if item in EXPANSION_PRODUCTS or item in FOOD_TYPES else CLASSIFIERS[item](title, quantity)
    variants = [
        variant.name for variant in VARIATIONS[item]
        if not variant.supplemental and isinstance(features, dict) and variant.matches(features)
    ]
    return list(dict.fromkeys([
        *variants,
        *(details[key] for key in ("容量・出力", "寸法・長さ", "重さ・対応体重", "機能") if key in details),
    ]))


def _rank(candidate, definition, uncovered):
    details = candidate["features"]
    priority = definition.priority(details) if definition.priority else ()
    return (*priority, len(set(candidate["variation_ids"]) & uncovered), len(details))


def _series(item, row):
    title = normalize_title(row["name"])
    if item in {"懐中電灯", "LEDランタン"}:
        model = re.search(r"\[([a-z]*\d{5,}(?:-[a-z]{2})?)(?:-\d+)?(?:-jp)?\]", title)
        if model:
            return model[1].removesuffix("-jp")
    if item == "カセットコンロ":
        model = re.search(r"\bcb-[a-z]+-(?:\d+[a-z]?|jr)\b", title)
        if model:
            return model[0]
    if item == "防災リュック" and re.search(r"ドライ\s*バッグ\s*防災\s*リュック\s*のみ", title):
        capacity = re.search(r"\d+\s*l\b", title)
        if capacity:
            return f"ドライバッグ {capacity[0]}"
    if item == "非常食" and "もっちりつや炊きおにぎり" in title:
        return "もっちりつや炊きおにぎり"
    if item == "介護食" and "とろとろ煮込み" in title:
        return "ハウス食品 やさしくラクケア とろとろ煮込み"
    if item == "ティッシュペーパー":
        for series in ("贅沢保湿", "フラワーボックス"):
            if series in title:
                return series
    if item == "紙コップ" and "ホールマークカフェ" in title:
        return "サンナップ ホールマークカフェ"
    if item == "体温計" and re.search(r"dretec|ドリテック", title) and (
        "to-206" in title or re.search(r"15秒.*(?:先が曲がる|やわらかタッチ)", title)
    ):
        return "ドリテック TO-206"
    if item == "抱っこひも" and re.search(r"cuby\s*ベビースリング", title):
        return "cuby メッシュベビースリング"
    if item == "マルチツール" and "ニードルノーズプライヤー" in title and re.search(r"9[-\s]*(?:イン|in)[-\s]*1", title):
        return "9機能のニードルノーズミニツール"
    # 容量・入り数だけが違う同一商品名をまとめる。保存期間と味は残す。
    title = re.sub(r"\d+(?:\.\d+)?\s*(?:食(?:分)?|回(?:分)?|人用|日分|個|袋|箱|本|缶|枚|ml|g)(?:入り|入)?", "", title)
    if item in EXPANSION_PRODUCTS:
        title = re.sub(r"\d+(?:\.\d+)?\s*(?:リットル|l(?![a-z])|着|組|双|ロール|台|セット)", "", title)
    title = re.sub(r"(?<=おやつ)\s*\d+\s*種", "", title)
    return re.sub(r"[\W_]+", "", title)


def _traits(row):
    return {
        (key, value) for key, value in row["features"].items()
        if key not in {"食数", "本数", "合計L", "使用回数"}
    }


def _matches_recorded_quantity(item, title, row):
    parsed = parse_quantity(item, title)
    if parsed.quantity == row["quantity"]:
        return True
    verification = row.get("meal_verification")
    return (
        item in {"離乳食", "介護食"}
        and parsed.reason == "販売単位あたりの数量を確定できません"
        and isinstance(verification, dict)
        and verification.get("kind") == "retail-portions"
        and verification.get("quantity") == row["quantity"]
        and bool(_url(verification.get("source_url")))
        and bool(verification.get("evidence"))
    )


def select_products(rows, items, *, scope=None, retain_asins=()):
    scope = scope if scope is not None else {item: VARIATIONS[item] for item in items}
    report = {"selected": [], "supplemental_selected": [], "candidates": [], "summary": {}}
    retain_asins = set(retain_asins)
    asin_counts = Counter(row["asin"] for row in rows if isinstance(row.get("asin"), str))
    for item in items:
        eligible = []
        reasons = Counter()
        for row in rows:
            if row.get("item") != item:
                continue
            title = normalize_title(row["name"]) if isinstance(row.get("name"), str) else ""
            supplement = _supplement(title) if item == "非常食" else None
            if supplement:
                packaging = re.search(r"\d+\s*(?:本|枚|袋|個|缶)(?:入り|入)?", title)
                if (supplement == "栄養補助食品・お菓子" and packaging
                        and _validate(row, item, requires_meals=False) is None
                        and asin_counts[row["asin"]] == 1):
                    features = {supplement: True, "包装表記": packaging[0]}
                    variants = [v for v in VARIATIONS[item] if v.supplemental and v.matches(features)]
                    eligible.append({
                        **row, "quantity": None, "unit": None, "unit_price": None,
                        "variations": [v.name for v in variants], "variation_ids": [v.id for v in variants],
                        "features": features,
                    })
                reason = f"補助食品候補（{supplement}）。必要食数には算入しない"
                reasons[reason] += 1
                report["candidates"].append({**row, "review_reason": reason})
                continue
            reason = _validate(row, item)
            if not reason and asin_counts[row["asin"]] > 1:
                reason = "入力に同一ASINが複数あり確認が必要"
            if not reason:
                if item in EXPANSION_PRODUCTS and row["asin"] not in retain_asins and not _matches_recorded_quantity(item, title, row):
                    result = "現行の数量解析と記録が一致しないため要確認"
                elif item == "非常食":
                    result = _food(title, row["quantity"], row.get("meal_verification"))
                elif item in EXPANSION_PRODUCTS or item in FOOD_TYPES:
                    if item in FOOD_TYPES and not row.get("food_components") and parse_quantity(item, title).quantity != row["quantity"]:
                        result = "食品の販売単位を確認できません"
                    else:
                        result = title_features(item, title, row)
                else:
                    result = CLASSIFIERS[item](title, row["quantity"])
                if isinstance(result, str):
                    reason = result
                else:
                    features = result
                    variants = [definition for definition in VARIATIONS[item] if definition.matches(features)]
                    if variants:
                        features.pop("title", None)
                        eligible.append({
                            **row, "variations": [v.name for v in variants],
                            "variation_ids": [v.id for v in variants], "features": features,
                            "unit_price": unit_price(row["price"], row["quantity"]),
                        })
                        continue
                    reason = "必要なバリエーションに該当しない"
            reasons[reason] += 1
            if row.get("status") == "success":
                report["candidates"].append({**row, "review_reason": reason})

        definitions = scope[item]
        representatives = {definition.id: [] for definition in definitions}
        remaining = {definition.id: definition.target for definition in definitions}
        chosen = []
        used_series = set()
        known_traits = set()
        available = list(eligible)
        def choose(winner, *, retained=False):
            available.remove(winner)
            used_series.add(_series(item, winner))
            known_traits.update(_traits(winner))
            covered = []
            for definition in definitions:
                if definition.id in winner["variation_ids"] and remaining[definition.id]:
                    remaining[definition.id] -= 1
                    representatives[definition.id].append(winner["asin"])
                    covered.append(definition.name)
            reason = "登録済み商品を維持" if retained else f"{'・'.join(covered)}を補完"
            evidence = "、".join(f"{key}={value}" if value is not True else key for key, value in winner["features"].items())
            chosen.append({**winner, "selection_reason": f"{reason}（{evidence}）" if evidence else reason})

        for row in sorted(eligible, key=lambda row: row["asin"]):
            if row["asin"] in retain_asins and set(row["variation_ids"]).intersection(remaining):
                choose(row, retained=True)

        for definition in definitions:
            while remaining[definition.id]:
                uncovered = {key for key, count in remaining.items() if count}
                choices = [
                    row for row in available
                    if definition.id in row["variation_ids"]
                    and (item == "飲料水" or _series(item, row) not in used_series)
                ]
                if not choices:
                    break

                def rank(row):
                    base = _rank(row, definition, uncovered)
                    if item == "飲料水":
                        return base
                    traceable = item == "モバイルバッテリー" and "メーカー表記" in row["features"]
                    if item in _MAKERS_WITH_PRODUCT_SPECS:
                        traceable = bool(re.search(_MAKERS_WITH_PRODUCT_SPECS[item], normalize_title(row["name"])))
                    return (traceable, *base[:-1], len(_traits(row) - known_traits), base[-1])

                # 同点時は価格や入力順に依存せず、ASIN順で確定する。
                choose(max(sorted(choices, key=lambda row: row["asin"]), key=rank))

        shortages = {v.id: max(0, v.required - len(representatives[v.id])) for v in definitions}
        uncovered = {key for key, count in shortages.items() if count}
        for row in available:
            in_scope = set(row["variation_ids"]) & set(remaining)
            if not in_scope:
                continue
            reason = (
                "選定済み商品と同じシリーズ・容量違い"
                if item != "飲料水" and _series(item, row) in used_series
                else "選定枠の目標数に到達" if not uncovered.intersection(in_scope)
                else "不足枠の候補。商品特性を追加確認"
            )
            reasons[reason] += 1
            if uncovered.intersection(in_scope):
                report["candidates"].append({**row, "review_reason": reason})
        supplemental_ids = {v.id for v in definitions if v.supplemental}
        supplemental = [row for row in chosen if supplemental_ids.intersection(row["variation_ids"])]
        report["supplemental_selected"].extend(supplemental)
        report["selected"].extend(row for row in chosen if row not in supplemental)
        report["summary"][item] = {
            "selected_count": len(chosen) - len(supplemental),
            "supplemental_count": len(supplemental),
            "covered": [v.name for v in definitions if v.id not in uncovered],
            "missing": [v.name for v in definitions if v.id in uncovered],
            "variations": [
                {
                    "id": v.id, "name": v.name, "purpose": v.purpose, "keywords": v.keywords,
                    "target": v.target, "minimum": v.required, "missing_count": shortages[v.id],
                    "supplemental": v.supplemental,
                    "representative_asins": representatives[v.id],
                    "candidates": [row for row in eligible if v.id in row["variation_ids"]],
                }
                for v in definitions
            ],
            "other_reasons": dict(reasons),
        }
    return report
