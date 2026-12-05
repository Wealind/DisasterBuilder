"""標準備蓄品目の対象区分、数量のルール、計算根拠。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class StockItem:
    category: str
    order: int
    legacy_id: int | None
    name: str
    unit: str
    home: str
    go: str
    basis: str


MASTER = (
    StockItem('飲料水', 1, 1, '飲料水', 'L', '必 P×D×3', '必 P×D', '水・全員。在宅3Lは公的目安。持ち出し1Lは携行用の独自初期目安で、1日の水分摂取量を保証しない'),
    StockItem('飲料水', 2, None, '給水袋・ポリタンク', '個', '必 2', '—', '官・独。給水拠点からの運搬。袋とタンクは商品バリエーション'),
    StockItem('非常食', 1, 42, '主食', '食', '必 P×D×3', '必 P×D×3', '食・独。常温食品も可、持ち出しは調理不要優先'),
    StockItem('非常食', 2, 43, 'おかず・スープ', '食分', '必 P×D×2', '必 P×D', '食・独。総合セットの確認済み内訳を使用'),
    StockItem('非常食', 3, 44, '栄養補助・お菓子', '食分', '推 P×D', '推 P×D', '食・独。食べ切り単位が確認できるもの'),
    StockItem('トイレ・洗面', 1, 3, '携帯トイレ', '回', '必 P×D×5', '必 P×D×5', '都ト。在宅の回数を参照し持ち出しにも採用'),
    StockItem('トイレ・洗面', 2, None, '口腔ケア用品', '回分', '必 P×D×2', '必 P×D×2', '官・独。断水対応のシート等。通常の歯ブラシは別途備蓄数に加えない'),
    StockItem('トイレ・洗面', 3, None, '身体拭きシート', '枚', '必 P×D', '必 P×D', '独。身体用の大判。ウェットティッシュと別用途'),
    StockItem('トイレ・洗面', 4, 8, 'トイレットペーパー', 'ロール', '推 切上(P×D×2÷7)', '推 B', '都ト・独。都の例は週1ロール、採用値は週2。巻長も確認'),
    StockItem('衛生用品', 1, 7, 'ウェットティッシュ', '枚', '推 P×D×10', '推 P×D×5', '官・独。手や身の回り用'),
    StockItem('衛生用品', 2, 11, '手指消毒用品', '本', '推 1', '推 1', '官・独。容量を比較表示'),
    StockItem('衛生用品', 3, 10, 'マスク', '枚', '推 P×D', '推 P×D', '官・独。人数に合ったサイズ'),
    StockItem('衛生用品', 4, 12, '生理用品', 'セット', '必 U', '必 U', '都・独。利用者ごとの普段使うもの1セット、現在の単位維持'),
    StockItem('衛生用品', 5, 9, 'ポリ袋・ゴミ袋', '枚', '推 30', '推 5', '都ト・独。簡易トイレ周辺・ごみ保管。湯せん用とは別'),
    StockItem('衛生用品', 6, None, '使い捨て手袋', '組', '推 P×D', '推 P', '独。汚物処理等。持ち出しは初期1人1組'),
    StockItem('衛生用品', 7, None, 'ティッシュペーパー', '箱 / 携帯パック', '推 切上(D×2÷7)', '推 P', '官・独。断水・衛生用途の世帯暫定値'),
    StockItem('照明・電源', 1, 4, '懐中電灯', '個', '必 2', '必 B', '官・独。両区分で兼用指定可'),
    StockItem('照明・電源', 2, 13, 'LEDランタン', '個', '推 3', '—', '独。停電時の室内照明。1個＝1台'),
    StockItem('照明・電源', 3, None, 'ヘッドライト', '個', '推 P', '推 P', '独。両手を空ける。兼用指定可'),
    StockItem('照明・電源', 4, 14, 'モバイルバッテリー', '個', '必 2', '必 B', '官・独。対応端子を確認、兼用指定可'),
    StockItem('照明・電源', 5, 15, '乾電池', '本', '必 規格別設定', '必 規格別設定', '官・独。参考12本は在宅のみ。異規格は相殺しない'),
    StockItem('照明・電源', 6, 16, '充電ケーブル', '本', '必 2', '必 B', '官・独。保管場所と持ち出し可否を確認した場合に兼用可'),
    StockItem('照明・電源', 7, None, 'ポータブル電源', '台', '任 1', '—', '独。停電対策を希望する場合。任意なので率に含めない'),
    StockItem('避難生活用品', 1, 17, '毛布', '枚', '推 P', '—', '官・独。在宅での保温'),
    StockItem('避難生活用品', 2, 5, 'アルミブランケット', '枚', '—', '必 P', '官・独。軽量持ち出し'),
    StockItem('避難生活用品', 3, None, '目隠しポンチョ', '枚', '—', '推 B', '独。避難時の排せつ・更衣・授乳の目隠し'),
    StockItem('避難生活用品', 4, 18, '使い捨てカイロ', '個', '推 P×D×2', '推 P×D', '官・独。冬季のみ。冬季ONなら在宅42・持ち出し3'),
    StockItem('避難生活用品', 5, 21, 'タオル', '枚', '推 P×2', '推 B', '官・独。断水・避難時の衛生'),
    StockItem('避難生活用品', 6, None, '着替え・下着', '組', '—', '推 P', '官・独。上下一式と下着を1組'),
    StockItem('避難生活用品', 7, None, '冷却用品', '個', '推 暑熱条件のみP', '推 暑熱条件のみP', '独。冷却タオル等。暑熱ONなら3 / 3、携行可能なものを選択'),
    StockItem('避難・安全用品', 1, 6, '防災リュック', '個', '—', '必 P', '官・独。容器本体。重量はリュック本体として一度だけ扱う'),
    StockItem('避難・安全用品', 2, None, 'ホイッスル', '個', '—', '推 P', '官補・独。救助への合図'),
    StockItem('避難・安全用品', 3, None, '防災ヘルメット', '個', '推 U', '推 U', '官・独。着用予定者。3人なら3 / 3、持ち出し時は着用扱い'),
    StockItem('避難・安全用品', 4, 19, 'レインコート', '着', '—', '推 P', '官・独。利用者が着用指定した分は収納重量から除外'),
    StockItem('避難・安全用品', 5, 20, '作業用手袋・軍手', '組', '推 P', '推 P', '官・独。保管場所と持ち出し可否を確認した場合に兼用可'),
    StockItem('避難・安全用品', 6, None, '布製ガムテープ', '巻', '推 2', '推 1', '独。表示・固定・仮補修。持ち出し分は在宅在庫から兼用可'),
    StockItem('避難・安全用品', 7, None, 'マルチツール', '個', '任 1', '任 1', '独。仮補修用。兼用指定可。商品候補は非刃物の工具機能中心'),
    StockItem('避難・安全用品', 8, None, '履き物', '足', '任 U', '任 U', '官・独。普段の履き物を避難用に指定可能。着用扱い'),
    StockItem('医療・救急', 1, 22, '救急セット', 'セット', '必 1', '必 1', '官・独。絆創膏を構成・補充品に。明示した共有セットは兼用可'),
    StockItem('医療・救急', 2, 23, '常備薬・処方薬', 'セット', '必 U', '必 U', '官・独。服用者ごとに本人・医療者の指示に沿って確保。用量は計算しない'),
    StockItem('医療・救急', 3, None, '体温計', '個', '推 1', '推 1', '官・独。兼用指定可'),
    StockItem('医療・救急', 4, None, 'お薬手帳', '冊', '—', '推 U', '独。本人分、参照可能な控えを含む'),
    StockItem('医療・救急', 5, None, '予備の眼鏡・コンタクトレンズ', 'セット', '推 U', '推 U', '官補・独。利用者のみ。眼鏡または本人の日数分のレンズを1セット、兼用可'),
    StockItem('情報・連絡', 1, 25, '携帯ラジオ', '台', '必 1', '必 1', '官・独。保管場所と持ち出し可否を確認した場合に兼用可'),
    StockItem('情報・連絡', 2, 26, '緊急連絡先メモ', '枚', '—', '必 B', '独。家族分の連絡先をまとめた控え'),
    StockItem('情報・連絡', 3, 27, '現金', 'セット', '—', '必 B', '官補・独。小銭を含む世帯分。金額は家庭で設定'),
    StockItem('情報・連絡', 4, None, '筆記用具', 'セット', '—', '推 1', '官・独。ペン・メモを1セット'),
    StockItem('情報・連絡', 5, None, '身分証明書等のコピー', 'セット', '—', '推 P', '官補・独。本人分の必要書類一式。実画像や番号はアプリに保存しない'),
    StockItem('調理・生活用品', 1, 28, 'カセットコンロ', '台', '必 1', '—', '熱・独。安全な別熱源や加熱不要の備蓄を確保している場合は対象外に設定可'),
    StockItem('調理・生活用品', 2, 29, 'カセットガス', '本', '必 D', '—', '熱・独。世帯1本／日。別熱源や加熱不要の備蓄を確保している場合は対象外に設定可'),
    StockItem('調理・生活用品', 3, 30, '紙皿', '枚', '任 P×D', '—', '調・独。断水時の洗い物軽減'),
    StockItem('調理・生活用品', 4, None, '紙コップ', '個', '推 P×D', '—', '調・独。断水時の飲料用'),
    StockItem('調理・生活用品', 5, None, '割り箸・使い捨てスプーン', '食分', '推 P×D×3', '推 P×D×3', '調・独。箸・スプーン等のどちらかで1食分。両方を重複要求しない'),
    StockItem('調理・生活用品', 6, 31, 'ラップ', '本', '推 1', '—', '調・独。断水時の食器の汚れ防止'),
    StockItem('調理・生活用品', 7, None, '耐熱調理用ポリ袋', '枚', '推 D×2', '—', '調・独。湯せん対応品。世帯1日2回、1回1枚を初期値'),
    StockItem('乳幼児用品', 1, 32, '粉ミルク・液体ミルク', 'セット', '必 U', '必 U', '配・独。利用児のみ。今の単位を維持し、1セットは各区分の日数に合わせ家庭で確認'),
    StockItem('乳幼児用品', 2, 33, '紙おむつ', '枚', '必 U×D×6', '必 U×D×6', '官・独。おむつ利用児のみ、既存値・サイズ選択'),
    StockItem('乳幼児用品', 3, 34, 'おしり拭き', '枚', '必 U×D×8', '必 U×D×8', '配・独。利用児のみ、既存値'),
    StockItem('乳幼児用品', 4, 35, '哺乳瓶', 'セット', '必 U', '必 U', '官・独。哺乳瓶利用児のみ。乳首等も含む旧単位を維持'),
    StockItem('乳幼児用品', 5, None, '離乳食', '食', '必 U×D×2', '必 U×D×2', '配・独。離乳期の該当児。初期2食/日を家庭で調整'),
    StockItem('乳幼児用品', 6, None, '抱っこひも', '個', '—', '推 U', '独。普段使用し、避難時に装着する家庭のみ。着用扱い'),
    StockItem('高齢者・介護用品', 1, 36, '介護用品', 'セット', '必 U', '必 U', '配・独。実際の利用者ごとに必要な日数分を一式確認'),
    StockItem('高齢者・介護用品', 2, 37, '大人用紙おむつ', '枚', '必 U×D×4', '必 U×D×4', '配・独。おむつ利用者のみ。既存値を使用'),
    StockItem('高齢者・介護用品', 3, None, '介護食', '食', '必 U×D×3', '必 U×D×3', '配・独。対象者分の主食を介護食へ振替し、同じ食事を二重計上しない'),
    StockItem('高齢者・介護用品', 4, None, '入れ歯・洗浄用品', 'セット', '推 U', '推 U', '配・独。使用者のみ、入れ歯と洗浄用品の日数分を一式確認'),
    StockItem('高齢者・介護用品', 5, None, '補聴器用電池', '本', '必 機器別の予備設定', '必 機器別の予備設定', '官補・独。利用者のみ。初期案は台数×装着本数×1交換、乾電池とは別'),
    StockItem('高齢者・介護用品', 6, None, '吸水パッド', '枚', '必 U×D×3', '必 U×D×3', '独。普段の利用者のみ。本人の交換頻度で上書き'),
    StockItem('ペット用品', 1, 38, 'ペットフード', '食', '必 A×D×2', '必 A×D×2', '都・独。既存値を初期値とし普段の給餌回数で調整。商品登録は保留'),
    StockItem('ペット用品', 2, 39, 'ペット用飲料水', 'L', '必 A×D', '必 A×D', '都・独。既存値1L/頭/日を初期目安として給水量を調整'),
    StockItem('ペット用品', 3, 40, 'ペット用トイレ', 'セット', '必 U×D', '必 U×D', '都・独。犬・猫などの種類と日常の消費量に応じて区分別目標を調整。旧セット単位を維持'),
    StockItem('ペット用品', 4, 41, 'ペットキャリー', '個', '—', '必 U', '都・独。キャリー利用頭数分。人間の人数による旧計算を修正、別持参'),
    StockItem('ペット用品', 5, None, 'リード・ハーネス', 'セット', '—', '必 U', '都・独。犬や普段から装着する猫など利用個体のみ。装着扱い'),
    StockItem('ペット用品', 6, None, 'ペット用常備薬', 'セット', '必 U', '必 U', '都・独。服薬中の個体のみ。投薬量や購入を自動提案しない'),
)


STANDARD_ADDITIONS = {"給水袋・ポリタンク", "口腔ケア用品", "身体拭きシート", "目隠しポンチョ"}
HOME_ADD_ONS = {"作業用手袋・軍手", "毛布", "タオル", "紙皿"}
NO_EXPIRY_ITEMS = {
    "給水袋・ポリタンク", "トイレットペーパー", "ポリ袋・ゴミ袋", "ティッシュペーパー",
    "懐中電灯", "LEDランタン", "ヘッドライト", "充電ケーブル", "毛布", "タオル", "アルミブランケット",
    "目隠しポンチョ", "着替え・下着", "紙皿", "紙コップ", "割り箸・使い捨てスプーン",
    "作業用手袋・軍手", "防災リュック", "レインコート", "ホイッスル", "マルチツール",
    "携帯ラジオ", "緊急連絡先メモ", "現金", "筆記用具", "お薬手帳", "ペットキャリー",
}
GO_ADD_ONS = {"手指消毒用品"}
GO_HOUSEHOLD_ITEMS = {"救急セット", "携帯ラジオ", "ポリ袋・ゴミ袋", "手指消毒用品"}
FAMILY_CATEGORIES = {"乳幼児用品": "infants", "高齢者・介護用品": "seniors", "ペット用品": "pets"}


def management_status(row, scope, item_id, selected, household, settings, state, priority, has_stock):
    """購入目標の対象と、登録済み在庫を表示する条件を返す。"""
    standard = row.legacy_id is not None or row.name in STANDARD_ADDITIONS
    additions = HOME_ADD_ONS if scope == "home" else GO_ADD_ONS
    if row.name in additions:
        standard = False
    allowed = getattr(row, scope) != "—"
    family = FAMILY_CATEGORIES.get(row.category)
    applicable_family = not family or household[family] > 0
    chosen = str(item_id) in selected.get(scope, ())
    managed = allowed and applicable_family and (standard or chosen)
    seasonal = CONDITIONS.get(row.name) in {"winter", "heat"}
    visible = has_stock or (managed and (state != "out" and (not seasonal or state == "active") or chosen))
    return {
        "managed": managed,
        "visible": visible,
        "addable": allowed and applicable_family and not standard and not chosen,
        "removable": chosen and not standard and not (state == "active" and priority == "essential"),
        "configurable": allowed and applicable_family and standard and not visible,
    }


LEGACY_NAMES = {
    "ポリ袋・ゴミ袋": "ポリ袋", "作業用手袋・軍手": "軍手", "現金": "現金・小銭",
    "粉ミルク・液体ミルク": "乳児用ミルク", "おしり拭き": "おしりふき",
    "哺乳瓶": "哺乳瓶・授乳用品", "大人用紙おむつ": "大人用おむつ",
    "ペット用トイレ": "ペット用トイレ用品", "ペットキャリー": "ペット用キャリー",
}
BY_NAME = {row.name: row for row in MASTER}
PRIORITIES = {"必": "essential", "推": "recommended", "任": "optional"}
CONDITIONS = {
    "使い捨てカイロ": "winter", "冷却用品": "heat",
    "カセットコンロ": "cooking", "カセットガス": "cooking",
}
INFANT_ITEMS = {"粉ミルク・液体ミルク", "紙おむつ", "おしり拭き", "哺乳瓶", "離乳食", "抱っこひも"}
PET_ITEMS = {"ペット用トイレ", "ペットキャリー", "リード・ハーネス", "ペット用常備薬"}
EXTERNAL = {"防災リュック", "防災ヘルメット", "履き物", "抱っこひも", "ペットキャリー", "リード・ハーネス"}


def apply_master(db):
    """既存行を再利用し、補充品の参照先を残す。コミットは呼出側で行う。"""
    from app.models import Category, Item

    categories = {category.name: category for category in db.query(Category)}
    ordered = list(dict.fromkeys(row.category for row in MASTER))
    for index, name in enumerate(ordered, 1):
        if name not in categories:
            categories[name] = Category(name=name)
            db.add(categories[name])
        categories[name].sort_order = index
    items = {item.name: item for item in db.query(Item)}
    for row in MASTER:
        item = items.get(row.name) or items.get(LEGACY_NAMES.get(row.name))
        if item is None:
            item = Item(name=row.name)
            db.add(item)
        item.name = row.name
        item.category = categories[row.category]
        item.unit = row.unit.split(" / ")[0]
        item.sort_order = row.order
        item.storage_type = "go" if row.home == "—" else "home" if row.go == "—" else "both"
        item.priority = PRIORITIES[(row.go if row.home == "—" else row.home)[0]]
        item.calculation_type = "fixed"
        item.is_active = True
    for name in ("絆創膏", "非常食"):
        if name in items:
            items[name].is_active = False
    db.flush()


def scope_rule(row, scope, people, days, infants, pets, settings, *, backpacks=1):
    from fractions import Fraction
    from math import ceil

    rule = getattr(row, scope)
    units = row.unit.split(" / ")
    unit = units[-1] if scope == "go" else units[0]
    if rule == "—":
        return 0, "out", None, unit
    priority = PRIORITIES[rule[0]]
    formula = rule[2:].removeprefix("暑熱条件のみ")
    config = settings.get(row.name, {})
    condition = CONDITIONS.get(row.name)
    choice = settings.get(condition) if condition else None
    conditional = "U" in formula or "設定" in formula or bool(condition) or row.category in FAMILY_CATEGORIES
    if (config.get("enabled") is False and (priority != "essential" or conditional)) or choice is False:
        return 0, "out", priority, unit
    if condition in {"winter", "heat"} and choice is None:
        return 0, "unset", priority, unit
    if (row.name in INFANT_ITEMS and infants == 0) or (row.name in PET_ITEMS and pets == 0):
        return 0, "out", priority, unit
    override = config.get(scope)
    if isinstance(override, (int, float)) and (0 if priority != "essential" else 1) <= override <= 100000:
        return override, "active" if override else "out", priority, unit
    if "設定" in formula:
        return 0, "unset", priority, unit
    count = config.get("users")
    if "U" in formula:
        if not isinstance(count, int) or count < 0:
            return 0, "unset", priority, unit
    values = {"P": people, "D": days, "U": count or 0, "A": pets, "B": max(1, backpacks or 0)}
    factors = formula.removeprefix("切上(").removesuffix(")").split("÷")
    quantity = Fraction(1)
    for term in factors[0].split("×"):
        quantity *= values[term] if term in values else Fraction(term)
    if len(factors) == 2:
        quantity /= int(factors[1])
    quantity = ceil(quantity)
    return quantity, "active" if quantity else "out", priority, unit


def summarize_readiness(results):
    summary = {}
    for scope in ("home", "go"):
        scoped = summary[scope] = {}
        for priority in ("essential", "recommended"):
            active = [row for row in results if row.get(f"{scope}_priority") == priority]
            required = [row for row in active if row[f"{scope}_state"] == "active"]
            scoped[priority] = {
                "total": len(required),
                "complete": sum(row[f"{scope}_shortage"] == 0 for row in required),
                "unset": sum(row[f"{scope}_state"] == "unset" for row in active),
            }
    return summary


SHARED = {"懐中電灯", "ヘッドライト", "モバイルバッテリー", "充電ケーブル",
          "防災ヘルメット", "作業用手袋・軍手", "布製ガムテープ", "マルチツール", "救急セット",
          "体温計", "予備の眼鏡・コンタクトレンズ", "携帯ラジオ", "哺乳瓶", "履き物"}
BATTERY_SIZES = {"単1形", "単2形", "単3形", "単4形", "9V形"}
FIRST_AID = {"絆創膏", "ガーゼ", "包帯", "医療用テープ", "傷用消毒用品", "はさみ", "ピンセット"}


def battery_spec(value):
    if not isinstance(value, str):
        return None
    value = value.strip().upper()
    if value in BATTERY_SIZES:
        return value
    for prefix in ("ボタン電池:", "その他:"):
        if value.startswith(prefix) and 0 < len(value.removeprefix(prefix).strip()) <= 30:
            return prefix + value.removeprefix(prefix).strip()
    return None


def battery_product_spec(title):
    import re
    import unicodedata

    title = unicodedata.normalize("NFKC", title)
    specs = set(re.findall(r"単[1-4]形|単[1-4](?=アルカリ|マンガン|リチウム|電池)|9[Vv](?=形|型|乾電池|電池)", title))
    specs.update(f"ボタン電池:{part.upper()}" for part in re.findall(r"(?<![A-Za-z0-9])(?:CR|LR|SR|BR)\d{2,4}[A-Z]?(?![A-Za-z0-9])", title))
    if len(specs) != 1:
        return None
    spec = specs.pop()
    return battery_spec(spec if spec.endswith("形") or ":" in spec else spec.upper() + "形")


def count_value(value):
    return value if isinstance(value, (int, float)) and 0 <= value <= 100000 else 0


def battery_rows(config, owned, scope):
    manual = {}
    for spec, count in config.get("targets", {}).get(scope, {}).items():
        if key := battery_spec(spec):
            manual[key] = max(manual.get(key, 0), count_value(count))
    device_totals = {}
    for device in config.get("devices", []):
        if device.get("power") != "battery" or device.get("scope") not in (scope, "both"):
            continue
        if spec := battery_spec(device.get("spec")):
            count = count_value(device.get("count")) * count_value(device.get("cells")) * count_value(device.get("reserves", 1))
            device_totals[spec] = device_totals.get(spec, 0) + count
    rows = []
    for spec in sorted(manual.keys() | device_totals.keys() | owned.keys()):
        required = max(manual.get(spec, 0), device_totals.get(spec, 0))
        quantity = count_value(owned.get(spec, 0))
        rows.append({"spec": spec, "required": required, "owned": quantity, "shortage": max(0, required - quantity)})
    return rows


SOURCES = {
    "水": ("農林水産省 災害時に備えた食品ストックガイド", "https://www.maff.go.jp/j/zyukyu/foodstock/chapter05.html", "命をつなぎとめる水"),
    "都ト": ("広報東京都 もしもの時に困らないトイレの備蓄", "https://www.koho.metro.tokyo.lg.jp/2025/09/01-1.html", "早速チェック"),
    "食": ("農林水産省 災害時に備えた食品ストックガイド", "https://www.maff.go.jp/j/zyukyu/foodstock/chapter03.html", "備蓄食品の選び方"),
    "熱": ("農林水産省 災害時に備えた食品ストックガイド", "https://www.maff.go.jp/j/zyukyu/foodstock/chapter07.html", "熱源を確保しよう"),
    "調": ("農林水産省 災害時に備えた食品ストックガイド", "https://www.maff.go.jp/j/zyukyu/foodstock/chapter08.html", "あると便利な備品類"),
    "配": ("農林水産省 要配慮者のための食品ストックガイド", "https://www.maff.go.jp/j/zyukyu/foodstock/guidebook/pdf/need_consideration_stockguide.pdf#page=4", "p.4"),
    "官": ("内閣府 ぼうさい 第99号", "https://www.bousai.go.jp/kohou/kouhoubousai/r02/99/pdf/bs99_4.pdf#page=4", "p.4"),
    "官補": ("内閣府 災害に備えて用意しておくもの", "https://www.bousai.go.jp/kyoiku/chikubousai/chikubo/chikubo/pdf/09_022_01.pdf#page=1", "p.1"),
    "都": ("東京備蓄ナビ", "https://www.bichiku.metro.tokyo.lg.jp/", "備蓄品目"),
}


def source_details(item):
    import re

    keys = re.split("[。・]", item.basis)
    keys = [key.split("／", 1)[0] for key in keys]
    return [dict(zip(("title", "url", "section"), SOURCES[key])) for key in keys if key in SOURCES]
