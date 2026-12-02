import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

from app.products.product_variations import EXPANSION_PRODUCTS, VARIATIONS, _STOCK_EXPANSION

UNITS = {
    "飲料水": "L", "非常食": "食", "携帯トイレ": "回",
    **{item: rules[0] for item, rules in EXPANSION_PRODUCTS.items()},
}
FOOD_TYPES = {
    "主食": {
        "アルファ米": r"アルファ(?:化)?米|α化米|安心米",
        "パックご飯": r"パックごはん|パックご飯|レトルトごはん|レトルトご飯|無菌包装米飯",
        "保存パン": r"(?<!フライ)パン(?!デミック)|ブレッド",
        "乾パン・クラッカー": r"乾パン|カンパン|クラッカー",
        "麺類": r"パスタ|うどん|そば|そーめん|そうめん|ラーメン",
        "その他の主食": r"ご飯|ごはん|白米|おにぎり|おかゆ|雑炊|リゾット|ピラフ|ライス",
    },
    "おかず・スープ": {
        "レトルト食品": r"レトルト|シチュー|カレー|ハンバーグ|レスキューフーズ.*(?:牛丼|中華丼|詰合せ)",
        "肉・魚の缶詰": r"(?:肉|魚|さば|サバ|いわし|ツナ|鮭|豚|鶏|やきとり|焼き鳥).*(?:缶詰|缶入り|缶セット)|缶詰.*(?:肉|魚|さば|サバ|いわし|ツナ|豚|やきとり)",
        "野菜のおかず": r"野菜のおかず|野菜(?:の|\s*)煮物|おかず\s*野菜|きんぴら|ひじき|切り干し",
        "スープ・味噌汁": r"スープ|ポタージュ|みそ汁|味噌汁|汁物",
        "野菜・果物の缶詰": r"(?:野菜|果物|フルーツ|みかん|桃|コーン).*缶詰|缶詰.*(?:野菜|果物|フルーツ|みかん|桃|コーン)",
    },
    "栄養補助・お菓子": {
        "保存ようかん": r"ようかん|羊羹",
        "栄養補助バー": r"カロリーメイト(?!.*ゼリー)|栄養(?:補助|調整).*バー|プロテインバー|満腹バー",
        "チョコレート": r"チョコバー|チョコレート(?!味|風味)",
        "保存用のお菓子": r"クッキー|ビスケット|キャンディ|保存用のお菓子|miniケーキ|ミニケーキ",
        "ゼリー": r"ゼリー",
        "野菜ジュース・栄養補助飲料": r"野菜ジュース|野菜生活|栄養補助飲料",
    },
}
UNITS.update({"主食": "食", "おかず・スープ": "食分", "栄養補助・お菓子": "食分"})


def food_types(item, title):
    title = normalize_title(title)
    matches = [name for name, pattern in FOOD_TYPES.get(item, {}).items() if re.search(pattern, title)]
    if item == "栄養補助・お菓子" and len(matches) > 1 and re.search(r"チョコレート味|チョコえいようかん", title):
        matches = [name for name in matches if name != "チョコレート"]
    if item == "主食" and len(matches) > 1 and not re.search(r"詰め合わせ|と\s*(?:パン|ごはん|ご飯)", title):
        return matches[:1]
    return matches


def food_product_kind(title, components=1):
    title = normalize_title(title)
    if components > 1 or re.search(r"総合セット|主食.{0,14}(?:おかず|スープ)|\d+食.{0,10}[+＋].{0,15}(?:スープ|おやつ)", title):
        return "総合セット"
    if re.search(r"詰[め合]わせ|アソート|\d+\s*種類|\d+\s*種|パン\s*(?:と|・|[+＋])\s*ごはん|ごはん\s*(?:と|・|[+＋])\s*パン", title):
        return "詰め合わせ"
    return "単品・同一品のまとめ買い"


COUNT = r"[1-9]\d*"
MULTIPLY = r"\s*[×x*]\s*"
PACK = r"(?:箱|ケース|パック|セット|袋)"
PACKS = rf"(?:{MULTIPLY}(?P<packs>{COUNT})\s*{PACK})?"
VOLUME = r"(?P<volume>\d+(?:\.\d+)?)\s*(?P<unit>ml|ミリリットル|l|リットル)(?![a-z])"
WATER = re.compile(
    rf"(?<![\d.,])(?P<total>合計|計|総容量\s*[:：]?)?\s*{VOLUME}"
    rf"(?:(?:\s*ペットボトル)?(?:{MULTIPLY}|\s+|\s*入り\s*)"
    rf"(?P<bottles>{COUNT})\s*本(?:\s*入り?)?)?{PACKS}"
)
WATER_REVERSED = re.compile(
    rf"(?<![\d.,])(?P<bottles>{COUNT})\s*本{MULTIPLY}{VOLUME}{PACKS}"
)
PER_USE_PACKAGING = re.compile(r"(?<!\d)1\s*回分(?:ずつ|ごと)?(?:の|を)?\s*個包装|個包装(?:の|で)?\s*1\s*回分")


@dataclass(frozen=True)
class QuantityResult:
    status: str
    quantity: float | None
    reason: str | None = None


def _finish(values: set[Decimal], totals: set[Decimal]) -> QuantityResult:
    if len(values) > 1 or len(totals) > 1 or (values and totals and values != totals):
        return QuantityResult("review", None, "数量表記が複数あり、合計を確定できません")
    if not (values or totals) or min(values or totals) <= 0:
        return QuantityResult("review", None, "販売単位あたりの数量を確定できません")
    return QuantityResult("success", float(next(iter(values or totals))))


def _water_quantity(title: str) -> QuantityResult:
    values = set()
    totals = set()
    bottle_volumes = set()
    standalone_volumes = set()
    # 本数が容量より前にある表記も、同じ容量を二重に拾わず処理する。
    spans = []
    for pattern in (WATER_REVERSED, WATER):
        for match in pattern.finditer(title):
            if any(match.start() < end and start < match.end() for start, end in spans):
                continue
            spans.append(match.span())
            fields = match.groupdict()
            volume = litres(fields["volume"], fields["unit"])
            quantity = volume * int(fields["bottles"] or 1) * int(fields["packs"] or 1)
            if fields.get("total"):
                totals.add(quantity)
            elif fields["bottles"] or fields["packs"]:
                bottle_volumes.add(volume)
                values.add(quantity)
            else:
                standalone_volumes.add(volume)
    if spans and _has_unmatched_packs(title, spans, r"本|箱|ケース|パック|セット"):
        return QuantityResult("review", None, "容量と本数・パッケージ数の対応が不明です")
    values.update(standalone_volumes - bottle_volumes)
    return _finish(values, totals)


def _has_unmatched_packs(title: str, spans: list[tuple[int, int]], units: str) -> bool:
    if any(re.match(r"\s*[×x*]\s*\d", title[end:]) for _, end in spans):
        return True
    if any(re.search(r"\d+\s*(?:種類|種|日分)\s*[×x*]\s*$", title[:start]) for start, _ in spans):
        return True
    ordered = sorted(spans)
    if any(title[end:start].strip() == "+" for (_, end), (start, _) in zip(ordered, ordered[1:])):
        return True
    return any(
        not any(start <= match.start() < end for start, end in spans)
        for match in re.finditer(rf"(\d+)\s*({units})", title)
        if match[1] != "1" or match[2] == "本"
    )


def _count_quantity(title: str, unit_pattern: str) -> QuantityResult:
    pattern = re.compile(
        rf"(?<![\d.,])(?P<total>合計|計)?\s*(?P<count>{COUNT})\s*"
        rf"(?:{unit_pattern})(?:\s*(?:入り|セット))?{PACKS}"
    )
    values = set()
    totals = set()
    spans = []
    for match in pattern.finditer(title):
        spans.append(match.span())
        quantity = Decimal(match["count"]) * int(match["packs"] or 1)
        (totals if match["total"] else values).add(quantity)
    if spans and _has_unmatched_packs(title, spans, r"箱|ケース|パック|セット"):
        return QuantityResult("review", None, "数量とパッケージ数の対応が不明です")
    return _finish(values, totals)


def normalize_title(name: str) -> str:
    title = unicodedata.normalize("NFKC", name).lower()
    title = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", title)
    return title.replace("✕", "×")


def explicit_counts(title: str, unit_pattern: str) -> set[int]:
    return {int(count) for count in re.findall(rf"(?<![\d.])(\d+)\s*(?:{unit_pattern})", title)}


def litres(value: str, unit: str) -> Decimal:
    return Decimal(value) / 1000 if unit in {"ml", "ミリリットル"} else Decimal(value)


FOOD_UNIT = r"食(?:\s*分)?(?!\s*[目人]|品|材|料)"


def food_count_title(title: str) -> str:
    # 内訳の合計が明示食数と一致する場合に限り、内訳を二重計上しない。
    breakdown = re.compile(r"(\d+)\s*種\s*[×x]\s*各?\s*(\d+)\s*食(?:分)?")
    parts = list(breakdown.finditer(title))
    if len(parts) == 1:
        part = parts[0]
        rest = title[:part.start()] + " " + title[part.end():]
        if explicit_counts(rest, FOOD_UNIT) == {int(part[1]) * int(part[2])}:
            return rest
    return title


def unit_price(price: int | None, quantity: float | None) -> float | None:
    return round(price / quantity, 3) if price is not None and quantity else None


def parse_quantity(item: str, name: str) -> QuantityResult:
    title = normalize_title(name)
    if not title.strip():
        return QuantityResult("review", None, "商品名を取得できません")
    if item == "飲料水":
        if re.search(r"浄水|給水袋|給水タンク|空ボトル|ペット用|炭酸|ウォータータンク", title) or not re.search(
            r"保存水|飲料水|天然水|ミネラルウォーター|備蓄水|長期保存.{0,8}水", title
        ):
            return QuantityResult("excluded", None, "飲料水の対象外です")
        return _water_quantity(title)
    if item in FOOD_TYPES:
        if not food_types(item, title) or re.search(r"ペット用|食品サンプル|空容器|訳あり|詰め合わせ.*お試し", title):
            return QuantityResult("excluded", None, "食品の分類または対象を確認できません")
        if re.search(r"\d+\s*日分.*\d+\s*人用|最大\s*\d+\s*食|約\s*\d+\s*食|\d+\s*[-~〜–]\s*\d+\s*(?:人前|食分)", title):
            return QuantityResult("review", None, "販売単位の確定食数を確認してください")
        if item != "主食" and food_types("主食", title) and re.search(r"セット|詰め合わせ", title):
            return QuantityResult("review", None, "総合セットの品目別内訳を確認してください")
        result = _count_quantity(food_count_title(title), FOOD_UNIT + r"|人前")
        if result.quantity is not None:
            return result
        # 個包装の即席スープは商品名に示された1食ずつの包装を数える。
        if item == "おかず・スープ" and re.search(r"個包装|フリーズドライ|即席|インスタント|カップスープ", title):
            return _count_quantity(title, r"袋|個")
        return result
    if item == "非常食":
        if re.search(r"ペット用|犬用|猫用|食品サンプル|空容器", title) or not re.search(
            r"非常食|保存食|保存パン|備蓄食|アルファ[米化]|安心米|防災食", title
        ):
            return QuantityResult("excluded", None, "非常食の対象外です")
        return _count_quantity(food_count_title(title), FOOD_UNIT)
    if item == "携帯トイレ":
        if re.search(r"ペット用|猫用|犬用|トイレブラシ|尿漏れ", title):
            return QuantityResult("excluded", None, "携帯トイレの対象外です")
        if re.search(r"(?:凝固剤|処理袋|汚物袋|排便袋|便座|本体)\s*(?:のみ|だけ|単品)|(?:袋|凝固剤)\s*別売", title):
            return QuantityResult("excluded", None, "トイレのセットに必要な用品が揃っていません")
        if not re.search(r"(?:簡易|携帯|非常用|災害用|防災|ポータブル)\s*トイレ|トイレ\s*(?:セット|防災)", title):
            return QuantityResult("excluded", None, "携帯トイレの対象外です")
        has_bags = re.search(r"処理袋|汚物袋|排便袋|便袋", title)
        has_agent = "凝固剤" in title
        if not (has_bags and has_agent) and (
            has_bags or has_agent or re.search(r"便座|詰め替え|補充|交換用|折りたたみ", title)
        ):
            return QuantityResult("review", None, "凝固剤と処理袋のセット内容を確認してください")
        result = _count_quantity(PER_USE_PACKAGING.sub(" ", title), r"回\s*(?:分|用|(?=セット))")
        bag_counts = re.findall(r"(?:処理袋|汚物袋|排便袋|便袋)\s*[:：]?\s*(\d+)\s*枚", title)
        if result.quantity is not None and any(int(count) < result.quantity for count in bag_counts):
            return QuantityResult("review", None, "使用回数に対して処理袋の枚数が不足しています")
        return result
    if item in EXPANSION_PRODUCTS:
        _, identity, count_units, exclude = EXPANSION_PRODUCTS[item]
        if not re.search(identity, title) or re.search(exclude, title):
            return QuantityResult("excluded", None, "用品本体の対象外です")
        if item in _STOCK_EXPANSION:
            if re.search(r"(?:防災|非常用|救急)(?:グッズ|用品)?\s*(?:リュック|セット)|\d+\s*点\s*(?:入り|セット)", title) and item in {
                "給水袋・ポリタンク", "使い捨て手袋", "ホイッスル", "マルチツール", "目隠しポンチョ",
            }:
                return QuantityResult("excluded", None, "他の用品との詰め合わせは対象外です")
            matched = sum(v.matches({"title": title}) for v in VARIATIONS[item])
            if not matched:
                return QuantityResult("review", None, "用品の機能・規格・用途を確認してください")
            if item in {"離乳食", "介護食", "補聴器用電池", "リード・ハーネス"} and matched > 1:
                return QuantityResult("review", None, "対象月齢・規格・サイズの内訳を確認してください")
            # 「10枚入 12個セット」の個数は同じ商品包装の倍率。
            title = re.sub(
                rf"(\d+\s*(?:{count_units})\s*入り?)\s*[【(]?\s*(\d+)\s*個セット",
                r"\1×\2パック", title,
            )
            title = re.sub(r"([×x*]\s*\d+)\s*個セット", r"\1パック", title)
        if item == "補聴器用電池":
            title = re.sub(
                r"(\d+\s*(?:粒|個|本|枚)(?:入り?)?)\s*(?:[×x*]\s*)?(\d+)\s*シート(?:セット)?",
                r"\1×\2パック", title,
            )
        if item == "ペット用飲料水":
            return _water_quantity(title)
        if item in {"口腔ケア用品", "身体拭きシート"}:
            title = re.sub(r"(?<!\d)1\s*(?:枚|本)\s*(?:で|ずつ)", " ", title)
        if item in {"離乳食", "介護食"} and re.search(
            r"冷凍|冷蔵|約\s*\d+\s*食|\d+\s*(?:日分|種類|種)\s*[×x*]\s*各?\s*\d+\s*食|"
            r"\d+\s*[-~〜]\s*\d+\s*[かカヶヵ]月", title
        ):
            return QuantityResult("review", None, "常温保存と販売単位の確定食数を確認してください")
        if item in {"離乳食", "介護食"}:
            title = re.sub(r"\d+\s*食分\s*の\s*(?:野菜|栄養)", " ", title)
        if item == "使い捨て手袋":
            if re.search(r"\d+(?:\s*/\s*\d+)+\s*枚|\b(?:xs|s|m|l|xl)(?:\s*/\s*(?:xs|s|m|l|xl)\b)+", title):
                return QuantityResult("review", None, "販売対象の手袋の入り数・サイズを確認してください")
            if re.search(r"\d+\s*(?:組|双)", title):
                count_units = r"組|双"
            else:
                pieces = _count_quantity(re.sub(r"枚入(?!り)", "枚入り", title), r"枚")
                if pieces.quantity is None or pieces.quantity % 2:
                    return QuantityResult("review", None, "手袋2枚を1組として数えられる販売単位を確認してください")
                return QuantityResult("success", pieces.quantity / 2)
        if item == "割り箸・使い捨てスプーン":
            count_units = r"膳|組|食分" if re.search(r"割り箸|割箸|わりばし", title) else r"本|個|食分"
        if item in {"懐中電灯", "LEDランタン"}:
            title = re.sub(r"(?:乾電池|電池)\s*(?:[×x*:：]\s*)?\d+\s*個(?:付属|付き|入り)?", " ", title)
        if item in {"懐中電灯", "LEDランタン", "充電ケーブル"}:
            identified_model = (
                re.search(r"gentos|ジェントス|パナソニック|オーム電機|サンワダイレクト", title)
                and re.search(r"\b[a-z]{1,4}-[a-z0-9]*\d+[a-z0-9-]*", title)
            )
            single_cable = item == "充電ケーブル" and re.search(r"\b(?:anker|ugreen)\b", title) and re.search(r"\d+(?:\.\d+)?\s*m\b", title)
            if (identified_model or single_cable) and not re.search(
                r"セット|まとめ買い|複数|パック|\d+\s*(?:台|個|本)(?![体入])|[×x*]\s*\d", title
            ):
                return QuantityResult("success", 1)
        if item == "乾電池":
            sizes = re.findall(r"単([1-4一二三四])(?:形|型|電池|\b)", title)
            if len({size.translate(str.maketrans("一二三四", "1234")) for size in sizes}) > 1:
                return QuantityResult("review", None, "異なる電池サイズの内訳を確認してください")
        if item == "生理用品":
            # 管理単位は既存の「セット」。販売包装内の枚数は商品名で提示する。
            packaging = re.split(r"\s*\+\s*(?:おまけ|オリジナル)", title, maxsplit=1)[0]
            packaging = re.sub(r"(\d+)\s*(?:枚|個|コ)入(?!り)", r"\1枚入り", packaging)
            packaging = re.sub(r"([×x*]\s*\d+)\s*(?:個|コ)", r"\1パック", packaging)
            packaging = re.sub(r"\((\d+)\s*(?:枚|個|コ)\)", r"計\1枚", packaging)
            if "昼夜セット" in packaging and re.search(r"計\s*\d+\s*(?:枚|個|コ)", packaging):
                return QuantityResult("success", 1)
            contents = _count_quantity(packaging, r"枚|個|コ")
            if contents.status == "success":
                return QuantityResult("success", 1)
            return QuantityResult("review", None, "ナプキンまたはショーツの販売包装と内容枚数を確認してください")
        if item == "使い捨てカイロ":
            count_units = r"個|枚"
        if item == "マスク":
            sizes = re.findall(r"ふつうサイズ|普通サイズ|小さ[め目]|子[ど供]も?用|キッズ", title)
            sizes = {re.sub(r"ふつう|普通", "普通", size) for size in sizes}
            if len(sizes) > 1 or re.search(r"\d+\s*\+\s*\d+\s*枚|[23]\s*サイズ|大人[・/兼と]子[ど供]も?用", title):
                return QuantityResult("review", None, "販売対象のサイズまたは枚数の内訳を確認してください")
        if item in {"大人用おむつ", "紙おむつ"}:
            sizes = set(re.findall(r"(?<![a-z0-9])(?:ss|s|m|l|ll|xl|xxl|[2-5]l)\s*サイズ", title))
            if len(sizes) > 1 or re.search(r"\d+\s*\+\s*\d+\s*枚", title):
                return QuantityResult("review", None, "販売対象のおむつサイズまたは枚数の内訳を確認してください")
        if item == "ペット用キャリー" and len(set(re.findall(r"(?<![a-z])(?:s|m|l|xl|xxl)\s*(?:サイズ|\(\s*\d)", title))) > 1:
            return QuantityResult("review", None, "販売対象のキャリーサイズを確認してください")
        if item == "乳児用ミルク":
            # 粉末重量・液体容量はタイトルで示し、明確な販売包装を1セットとして扱う。
            packaging = re.split(r"\s*\+\s*(?:おまけ|オリジナル|\d+(?:\.\d+)?\s*g\s*[×x*])", title, maxsplit=1)[0]
            portions = re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(ml|g)\s*[×x*]\s*(\d+)\s*(?:缶|袋|本)", packaging)
            capacities = set(re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(ml|g)\b", packaging))
            if len(portions) == 1:
                volume, unit, count = portions[0]
                total = str(Decimal(volume) * int(count))
                if capacities <= {(volume, unit), (total, unit)} and not re.search(r"[×x*]\s*\d+\s*(?:缶|袋|本)\s*[×x*]|\+|\d+\s*(?:缶|袋|本)\s*入", packaging):
                    return QuantityResult("success", 1)
            if len(capacities) == 1 and not re.search(r"[×x*]\s*\d|まとめ買い|\+|\d+\s*(?:缶|袋|本|セット)", packaging):
                return QuantityResult("success", 1)
        if item == "カセットコンロ" and re.search(
            r"\([^)]*(?:コンロ|ストーブ)[^)]*\)\s*\([^)]*(?:コンロ|ストーブ)[^)]*\)", title
        ):
            return QuantityResult("review", None, "コンロ本体と付属品の販売構成を確認してください")
        if item == "モバイルバッテリー":
            title = re.sub(r"電池セル(?:を)?\s*\d+\s*個|\d+\s*個\s*(?:の\s*)?(?:usb[^ ]{0,12})?(?:出力)?ポート|\d+\s*台\s*(?:まで|の)?同時充電", " ", title)
            if re.search(r"\d+\s*mah", title) and not re.search(
                r"セット|まとめ買い|\d+\s*(?:個|台|パック)|[×x*]\s*\d", title
            ):
                return QuantityResult("success", 1)
        if item == "毛布":
            title = re.sub(r"\d+\s*枚(?:重ね|合わせ)", " ", title)
        if item == "救急セット":
            # 20点・124点などはキットの構成点数。販売セット数とは別に扱う。
            title = re.sub(r"\b\d{2,}\s*点(?!\s*セット)", " ", title)
        if item == "レインコート" and "使い捨て" in title:
            count_units = r"着|枚"
        if item == "ペット用キャリー":
            title = re.sub(r"\d+\s*個\s*(?:の\s*)?(?:車輪|キャスター)|(?:車輪|キャスター)\s*\d+\s*個", " ", title)
        if item == "防災リュック":
            title = re.sub(r"ポケット\s*(?:が|[:：])?\s*\d+\s*個", " ", title)
            if re.search(r"単品|(?:リュック|バッグ|本体)のみ|中身なし", title) and not re.search(r"まとめ買い|\d+\s*(?:個|点|袋|本|台)|[×x*]\s*\d", title):
                return QuantityResult("success", 1)
        title = re.sub(rf"((?:{count_units}))入(?!り)", r"\1入り", title)
        title = re.sub(rf"((?:{count_units})(?:入り|セット)?)\s*\(\s*[×x*]\s*(\d+)\s*\)", r"\1×\2パック", title)
        if count_units in {"枚", "ロール"}:
            title = re.sub(r"([×x*]\s*\d+)\s*個(?:セット|入り|入)?", r"\1パック", title)
            if re.search(r"\d+\s*個|\([×x*]\s*\d+\)|(?<![×x*])\d+\s*(?:箱|パック)入り", title):
                return QuantityResult("review", None, "枚数・ロール数と包装数の対応を確認してください")
        result = _count_quantity(title, rf"(?:{count_units})(?!用|入れ|口|組み)")
        if item == "乳児用ミルク" and result.quantity is None:
            if re.search(r"はじめてセット|防災セット", title) and not re.search(r"\d+\s*セット|まとめ買い|[×x*]\s*\d+\s*セット", title):
                return QuantityResult("success", 1)
        single_units = {
            "毛布", "レインコート", "救急セット", "携帯ラジオ", "カセットコンロ",
            "哺乳瓶・授乳用品", "ペット用キャリー", "ペット用トイレ用品",
            "給水袋・ポリタンク", "ヘッドライト", "目隠しポンチョ", "冷却用品",
            "ホイッスル", "防災ヘルメット", "体温計", "抱っこひも", "ポータブル電源",
            "マルチツール", "リード・ハーネス", "筆記用具",
        }
        if (
            item in single_units
            and result.reason == "販売単位あたりの数量を確定できません"
            and not re.search(r"まとめ買い|複数個|\d+\s*(?:枚|個|台|着|本|セット|パック|点|箱)|[×x*]\s*\d+\s*(?:点|箱|セット|パック)", title)
        ):
            return QuantityResult("success", 1)
        return result
    raise ValueError(f"対象外の品目: {item}")
