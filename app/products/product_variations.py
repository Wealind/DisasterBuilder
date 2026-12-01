import re
from dataclasses import dataclass, replace
from typing import Callable


@dataclass(frozen=True)
class Variation:
    id: str
    name: str
    purpose: str
    keywords: tuple[str, ...]
    matches: Callable[[dict], bool]
    target: int = 1
    priority: Callable[[dict], tuple] | None = None
    minimum: int | None = None
    supplemental: bool = False

    @property
    def required(self):
        return self.target if self.minimum is None else self.minimum


def _shelf_life(features):
    return (features.get("保存年数", 0),)


def _water_bulk(features):
    return features["本数"], features.get("保存年数", 0)


VARIATIONS = {
    "飲料水": (
        Variation("water-long-life", "長期保存タイプ", "7年以上の保存期間", ("保存水 10年",), lambda f: f.get("保存年数", 0) >= 7, priority=_shelf_life),
        Variation("water-500ml-small", "500ml・少量セット", "500 mL、12本以下。持ち出しや補充", ("保存水 500ml 6本",), lambda f: f["一本あたりL"] == 0.5 and f["本数"] <= 12),
        Variation("water-500ml-bulk", "500ml・大容量セット", "500 mL、13本以上。家族分の備蓄", ("保存水 500ml 24本",), lambda f: f["一本あたりL"] == 0.5 and f["本数"] > 12, priority=_water_bulk),
        Variation("water-2l-small", "2L・少量セット", "2 L、6本以下。自宅備蓄の補充", ("保存水 2L 6本",), lambda f: f["一本あたりL"] == 2 and f["本数"] <= 6),
        Variation("water-2l-bulk", "2L・大容量セット", "2 L、7本以上。まとめ備蓄", ("保存水 2L 12本",), lambda f: f["一本あたりL"] == 2 and f["本数"] > 6, priority=_water_bulk),
        Variation("water-car", "車載用パウチ", "車内保管用途とパウチ容器の明記", ("車載用 保存水",), lambda f: f.get("車内保管") and f.get("パウチ")),
    ),
    "非常食": (
        Variation("food-alpha-rice", "アルファ米・ご飯類", "アルファ米や調理済みご飯などの主食",
                  ("非常食 アルファ米 ご飯 食セット",),
                  lambda f: f.get("ご飯類") and not f.get("総合セット"), target=7, minimum=5),
        Variation("food-bread", "保存パン", "パンが主体で食数が明記された備蓄食",
                  ("非常食 保存パン 食セット 味",),
                  lambda f: f.get("パン") and not f.get("総合セット"), target=5, minimum=3),
        Variation("food-retort", "レトルト・おかず類", "食数が明記された主食付き・完結型の食事",
                  ("ホリカフーズ レスキューフーズ 一食ボックス 牛丼 シチュー カレー 非常食",),
                  lambda f: f.get("レトルト・おかずの食事"), target=6, minimum=4),
        Variation("food-ready", "調理不要・そのまま食べられる食品", "水や加熱を必要としない食事",
                  ("非常食 水不要 そのまま食べられる 食セット",),
                  lambda f: f.get("調理不要の表記"), target=5, minimum=3),
        Variation("food-snack", "栄養補助食品・お菓子", "個数など包装表記を確認した補助食品。必要食数と登録対象から除外",
                  ("防災 備蓄 栄養補助食品 ようかん 保存お菓子",),
                  lambda f: f.get("栄養補助食品・お菓子"), target=5, minimum=3, supplemental=True),
        Variation("food-soup", "スープ・汁物", "食事として登録する場合は主食付きが明記された商品",
                  ("非常食 スープリゾット イザメシ 食 セット",),
                  lambda f: f.get("汁物付きの食事"), target=3, minimum=2),
        Variation("food-assorted", "総合非常食セット", "複数の献立・主食を組み合わせ、明示食数が確認できるセット",
                  ("非常食 詰め合わせ 主食 3日分 食セット",),
                  lambda f: f.get("総合セット"), target=6, minimum=4),
        Variation("food-long-life", "超長期保存食品", "食事全体で10年以上の保存期間が明記された食品",
                  ("サバイバルフーズ 大缶 洋風とり雑炊 25年保存",),
                  lambda f: f.get("保存年数", 0) >= 10, target=3, minimum=1, priority=_shelf_life),
    ),
    "携帯トイレ": (
        Variation("toilet-individual", "個包装タイプ", "1回分ずつ携行できるセット", ("携帯トイレ 個包装 凝固剤 汚物袋 防災",), lambda f: f.get("個包装")),
        Variation("toilet-small", "少量セット", "20回以下。少人数や補充向け", ("非常用トイレ 10回分 凝固剤 汚物袋 セット",), lambda f: f["使用回数"] <= 20),
        Variation("toilet-standard", "標準セット", "21〜99回。一般家庭の備蓄", ("非常用トイレ 50回分",), lambda f: 21 <= f["使用回数"] < 100, target=2),
        Variation("toilet-bulk", "大容量セット", "100回以上。大人数や長期の備蓄", ("非常用トイレ 100回分",), lambda f: f["使用回数"] >= 100),
        Variation("toilet-long-life", "長期保存タイプ", "15年以上の保存期間", ("非常用トイレ 15年保存",), lambda f: f.get("保存年数", 0) >= 15, target=2, priority=_shelf_life),
    ),
}


EXPANSION_PRODUCTS = {
    "懐中電灯": ("個", r"懐中電灯|ハンドライト|フラッシュライト", r"個", r"交換用|ホルダー|マウント|ヘッドライト"),
    "アルミブランケット": ("枚", r"(?:アルミ|エマージェンシー|サバイバル).{0,12}(?:ブランケット|毛布|シート)|(?:防寒|保温)アルミシート", r"枚", r"寝袋|テント|目隠し"),
    "防災リュック": ("個", r"リュック|バックパック", r"個", r"中身付き|中身入り|防\s*災セット|避難セット|リュックカバー|交換用|\d+\s*点\s*セット|簡易トイレ|保存食"),
    "ウェットティッシュ": ("枚", r"ウェットティッシュ|ウェットシート|ウエットティッシュ", r"枚", r"ケースのみ|おしりふき|掃除用|液晶|oaクリーナー|画面クリーナー"),
    "トイレットペーパー": ("ロール", r"トイレット(?:ペーパー|ロール)", r"ロール", r"ホルダー|携帯トイレ"),
    "ポリ袋": ("枚", r"ポリ袋|ごみ袋|ゴミ袋", r"枚", r"スタンド|ホルダー|凝固剤"),
    "マスク": ("枚", r"(?=.*(?:不織布|使い捨て)).*マスク", r"枚", r"美容|シートマスク|フェイスパック|収納|アイマスク|ガスマスク"),
    "手指消毒用品": ("本", r"手指.{0,8}消毒|手指.{0,8}アルコール", r"本", r"空ボトル|スタンド|ディスペンサー|詰め替え|詰替"),
    "生理用品": ("セット", r"生理用品|ナプキン|ロリエ|ソフィ|エリス|昼夜セット", r"セット", r"ポーチのみ|収納ケースのみ|シンクロフィット|ナプキンホルダー|布ナプキン|おりもの|タンポン|月経カップ|サニタリーショーツ"),
    "LEDランタン": ("個", r"led.{0,12}ランタン|ランタン.{0,12}led", r"個", r"スタンド|交換用|ランタンシェード|ガスランタン"),
    "モバイルバッテリー": ("個", r"モバイルバッテリー|モバイル電源", r"個|台", r"交換用|ケースのみ|ポータブル電源|充電(?:用)?ドック|充電ステーション"),
    "乾電池": ("本", r"乾電池|アルカリ電池", r"本", r"充電池|充電器|電池ケース|ボタン電池|懐中電灯"),
    "充電ケーブル": ("本", r"充電ケーブル|usb.{0,8}ケーブル|ライトニングケーブル|lightning.{0,4}ケーブル|[234][-\s]*in[-\s]*1.{0,4}ケーブル", r"本", r"延長|電源コード|変換アダプタ|電源アダプター|ケーブル.{0,5}付き\s*\d+本"),
    "毛布": ("枚", r"毛布|フリースブランケット", r"枚", r"アルミ|電気毛布|カバー|ペット用"),
    "使い捨てカイロ": ("個", r"カイロ", r"個", r"充電式|繰り返し|繰返し|ケースのみ"),
    "レインコート": ("着", r"レインコート|レインポンチョ|雨合羽", r"着", r"リュックカバー|ペット用|自転車カバー"),
    "軍手": ("組", r"軍手", r"組|双", r"指サック|子供用"),
    "タオル": ("枚", r"タオル", r"枚", r"タオル掛け|タオルハンガー|ペーパー|使い捨て"),
    "救急セット": ("セット", r"救急(?:セット|キット)|応急(?:手当|処置)セット|ファーストエイド\s*キット", r"セット", r"空ケース|ポーチのみ|薬箱のみ|中身なし"),
    "絆創膏": ("枚", r"絆創膏|ばんそうこう|バンドエイド", r"枚", r"液体|テープのみ"),
    "携帯ラジオ": ("台", r"ラジオ", r"台", r"カーラジオ|アンテナのみ|交換用|スピーカーのみ"),
    "カセットコンロ": ("台", r"カセット(?:コンロ|こんろ)", r"台", r"プレートのみ|ボンベのみ|収納ケース|交換用|コンロガード|^ストーブ風防|カセットコンロ\s*風防\s*折りたたみ|風防(?:板|リング)|ウインドスクリーン|汎用|互換性"),
    "カセットガス": ("本", r"カセット(?:ガス|ボンベ)|cb缶", r"本", r"カバー|交換アダプタ|収納ケース|ガス抜き"),
    "紙皿": ("枚", r"紙皿|ペーパープレート", r"枚", r"皿立て|プレートホルダー"),
    "ラップ": ("本", r"(?:食品用|食品包装|サラン|クレ|ポリ|キッチン)ラップ", r"本", r"カッターのみ|ケースのみ|ストレッチフィルム"),
    "乳児用ミルク": ("セット", r"乳児用ミルク|乳児用調製粉乳|乳児用液体ミルク|ほほえみ.*らくらくミルク|(?:新生児|0[かヵヶカ]月|乳児).*?(?:粉ミルク|液体ミルク)|(?:粉ミルク|液体ミルク).*?(?:新生児|0[かヵヶカ]月|乳児)", r"セット", r"フォローアップ|グローアップ|粉ミルクケース|ペット用|お試し|スプーン|試供品|セット買い|粉ミルク.*液体ミルク|液体ミルク.*粉ミルク|\[旧品\]"),
    "紙おむつ": ("枚", r"(?:おむつ|オムツ)", r"枚", r"大人用|介護用|ペット用|布おむつ|処理袋"),
    "おしりふき": ("枚", r"おしりふき|おしり拭き|お尻拭き", r"枚", r"ケースのみ|ペット用|大人用"),
    "哺乳瓶・授乳用品": ("セット", r"哺乳瓶|哺乳びん|授乳セット", r"セット", r"乳首のみ|ケースのみ|ブラシのみ|ペット用"),
    "介護用品": ("セット", r"介護.{0,12}セット|口腔ケア\s*セット|口腔ケアスポンジ.{0,35}\d+\s*セット|清拭.{0,15}セット|セット.{0,25}清拭|セット.{0,25}からだふき", r"セット", r"おむつ|オムツ|ペット用"),
    "大人用おむつ": ("枚", r"(?:大人用|介護用).{0,12}(?:おむつ|オムツ)|(?:おむつ|オムツ).{0,12}(?:大人用|介護用)", r"枚", r"尿[取と]りパッド|タイプ用パッド|ペット用|処理袋"),
    "ペットフード": ("食", r"ペットフード|ドッグフード|キャットフード|犬用.{0,12}総合栄養食|猫用.{0,12}総合栄養食", r"食分|食", r"おやつ|トリーツ|栄養補助"),
    "ペット用飲料水": ("L", r"(?:ペット用|犬猫用|犬用|猫用).{0,12}(?:飲料水|飲用水|天然水)", "", r"給水器|空ボトル|ウォーターサーバー"),
    "ペット用トイレ用品": ("セット", r"(?:ペット用|犬用|猫用).{0,12}トイレ.{0,12}セット|デオシート\s*消臭ラボ\s*トイレシステム本体セット", r"セット", r"交換用|スコップのみ|メッシュのみ|取替用"),
    "ペット用キャリー": ("個", r"(?:ペット|犬用|猫用).{0,12}キャリ|キャリ.{0,12}(?:ペット|犬用|猫用)", r"個", r"カバーのみ|交換用|マットのみ"),
}


def _title_variation(id, name, purpose, keyword, pattern):
    return Variation(id, name, purpose, (keyword,), lambda features: bool(re.search(pattern, features["title"])))


# https://www.iwatani.co.jp/jpn/consumer/products/cg/cb/cb-250-3pg/
LOW_TEMPERATURE_GAS = r"低温対応|寒冷地|cb[\s-]*250[\s-]*3pg\b"


ADULT_PANTS = r"パンツ(?:型|タイプ|式)|(?<!リラ)パンツ(?!.*テープ)"


VARIATIONS.update({
    "懐中電灯": (
        _title_variation("flashlight-usb", "充電式", "USBなどでの充電", "防災 懐中電灯 USB充電式", r"usb|充電式"),
        _title_variation("flashlight-battery", "乾電池式", "交換可能な乾電池", "防災 LED 懐中電灯 乾電池式", r"乾電池|単[三四34](?:形|電池)"),
        _title_variation("flashlight-compact", "小型・軽量", "持ち出し向けの小型ライト", "小型 軽量 LED 懐中電灯 防災", r"コンパクト|軽量|小型|ポケット"),
    ),
    "アルミブランケット": (
        _title_variation("blanket-compact", "携帯用", "携行向け", "アルミブランケット 防災 コンパクト", r"コンパクト|軽量|携帯"),
        _title_variation("blanket-quiet", "静音タイプ", "使用時の音を抑える", "防災 アルミブランケット 静音", r"静音|音がしにくい"),
        _title_variation("blanket-reinforced", "厚手・多層", "厚みや耐久性", "アルミブランケット 防災 厚手", r"厚手|多層|破れにくい"),
    ),
    "防災リュック": (
        _title_variation("backpack-compact", "小型・軽量", "軽量なリュック本体", "防災リュック 単品 軽量", r"コンパクト|軽量|小型|軽く"),
        _title_variation("backpack-weatherproof", "撥水・防水", "雨対策を明示", "防災リュック 単品 撥水 防水", r"撥水|防水"),
        _title_variation("backpack-reflective", "反射材付き", "反射材を明示", "防災リュック 単品 反射材", r"反射材|反射テープ|反射板|反射ライン"),
    ),
    "ウェットティッシュ": (
        _title_variation("wipes-alcohol", "アルコール配合", "アルコール配合の使い捨てシート", "ウェットティッシュ アルコール 除菌 枚入り", r"^(?!.*(?:ノンアルコール|アルコール(?:不使用|フリー))).*アルコール"),
        _title_variation("wipes-non-alcohol", "ノンアルコール", "アルコール不使用", "ウェットティッシュ ノンアルコール 枚入り", r"ノンアルコール|アルコール(?:不使用|フリー)"),
    ),
    "トイレットペーパー": (
        _title_variation("toilet-paper-single", "シングル", "シングル巻き", "トイレットペーパー シングル ロール", r"シングル"),
        _title_variation("toilet-paper-double", "ダブル", "ダブル巻き", "トイレットペーパー ダブル ロール", r"ダブル"),
    ),
    "ポリ袋": (
        _title_variation("bags-thick", "厚手", "強度・厚みを明示", "ポリ袋 ゴミ袋 厚手 枚入り", r"厚手|破れにくい|高強度"),
        _title_variation("bags-handle", "持ち手付き", "口を結びやすい袋", "ポリ袋 ゴミ袋 持ち手付き 枚入り", r"持ち手|手提げ|取っ手"),
        _title_variation("bags-compact", "小分け用", "携行品や衛生用品を分けられる5〜15L", "ポリ袋 小型 10L 枚入り", r"(?<![\d.])(?:[5-9]|1[0-5])\s*(?:l\b|リットル)"),
        _title_variation("bags-standard", "家庭用", "生活ごみをまとめる45〜59L", "防災 ゴミ袋 45L 厚手 枚入り", r"(?<![\d.])(?:4[5-9]|5\d)\s*(?:l\b|リットル)"),
        _title_variation("bags-large", "大型", "かさばる廃棄物向けの60L以上", "防災 ゴミ袋 70L 厚手 枚入り", r"(?<![\d.])(?:[6-9]\d|[1-9]\d{2,})\s*(?:l\b|リットル)"),
    ),
    "マスク": (
        _title_variation("mask-pleated", "プリーツ型", "ひだのある使い捨てマスク", "不織布 マスク プリーツ 枚入り", r"プリーツ"),
        _title_variation("mask-shaped", "立体型", "立体形状の折りたたみ型", "不織布 マスク 立体 枚入り", r"^(?!.*プリーツ).*(?:立体|3d)"),
    ),
    "手指消毒用品": (
        _title_variation("sanitizer-gel", "ジェル", "ジェル状の手指用消毒剤", "手指消毒 ジェル 本セット", r"ジェル"),
        _title_variation("sanitizer-spray", "スプレー", "噴霧型の手指用消毒剤", "手指消毒 スプレー 本セット", r"スプレー|ミスト"),
    ),
    "生理用品": (
        _title_variation("menstrual-mixed", "昼夜用のセット", "昼用と夜用の組み合わせ", "生理用品 昼用 夜用 セット 防災", r"昼夜セット|昼用.*夜用|夜用.*昼用"),
        _title_variation("menstrual-day", "昼用ナプキン", "長さ・羽の有無を選べる昼用", "生理用ナプキン 昼用 羽つき 枚", r"^(?!.*(?:夜用|ショーツ)).*(?:昼用|昼~|ふつうの日用|昼の日)"),
        _title_variation("menstrual-night", "夜用ナプキン", "長さ・吸収量を選べる夜用", "生理用ナプキン 夜用 羽つき 枚", r"^(?!.*(?:昼用|ショーツ)).*夜用"),
        _title_variation("menstrual-shorts", "ショーツ型", "夜間や長時間向けのショーツ型", "ショーツ型ナプキン 枚", r"安心ショーツ|超熟睡ショーツ|ショーツ型ナプキン|ショーツ.*ナプキン"),
    ),
    "LEDランタン": (
        _title_variation("lantern-usb", "充電式", "USBなどで本体を充電", "LEDランタン USB充電式 個", r"usb.{0,8}充電|充電式"),
        _title_variation("lantern-battery", "乾電池式", "交換できる乾電池", "LEDランタン 乾電池式 個", r"乾電池|単[一二三四1234](?:形|電池)"),
    ),
    "モバイルバッテリー": (
        _title_variation("power-bank-light", "携行向け小型", "軽量・小型で10,000mAh以下", "モバイルバッテリー 軽量 小型 10000mAh以下", r"(?=.*(?:軽量|小型|コンパクト)).*(?<![\d,.])(?:[1-9]\d{0,3}|10[,]?000)\s*mah"),
        _title_variation("power-bank-large", "大容量", "20,000mAh以上の容量を明示", "モバイルバッテリー 20000mAh 同時充電", r"(?<![\d,.])(?:[2-9]\d[,]?\d{3}|[1-9]\d{2,}[,]?\d{3})\s*mah"),
        _title_variation("power-bank-multi", "複数機器対応", "複数機器の同時充電", "モバイルバッテリー 複数台 同時充電 個", r"同時充電|同時出力|複数台"),
        _title_variation("power-bank-integrated", "ケーブル・端子一体型", "別途ケーブルを持たずに使える", "モバイルバッテリー ケーブル内蔵 個", r"ケーブル(?:内蔵|一体型)|端子一体型"),
    ),
    "乾電池": (
        _title_variation("battery-aa", "単3形", "単3形の機器用", "アルカリ乾電池 単3形 本", r"単[三3](?:形|型|電池|\b)"),
        _title_variation("battery-aaa", "単4形", "単4形の機器用", "アルカリ乾電池 単4形 本", r"単[四4](?:形|型|電池|\b)"),
        _title_variation("battery-d", "単1形", "単1形指定のランタンなど", "アルカリ乾電池 単1形 本", r"単[一1](?:形|型|電池|\b)"),
        _title_variation("battery-c", "単2形", "単2形指定の機器用", "アルカリ乾電池 単2形 本", r"単[二2](?:形|型|電池|\b)"),
    ),
    "充電ケーブル": (
        _title_variation("cable-usb-c", "USB-C to USB-C", "両端がUSB-Cのケーブル", "充電ケーブル USB C to USB C 本", r"^(?!.*(?:[23]\s*in\s*1|マルチ端子|複数端子)).*(?:両端usb|usb[\s-]*c\s*(?:to|&|/|[-→])\s*usb[\s-]*c|type[\s-]*c\s*(?:to|&|/|[-→])\s*type[\s-]*c)"),
        _title_variation("cable-usb-a-to-c", "USB-A to USB-C", "従来のUSB-A電源とUSB-C機器を接続", "充電ケーブル USB A to USB C 本", r"^(?!.*(?:[23]\s*in\s*1|マルチ端子|複数端子)).*(?:usb[\s-]*a.*(?:usb[\s-]*c|type[\s-]*c)|(?:usb[\s-]*c|type[\s-]*c).*usb[\s-]*a)"),
        _title_variation("cable-lightning", "Lightning", "Lightning端子の機器用", "充電ケーブル Lightning 本", r"^(?!.*(?:[23]\s*in\s*1|マルチ端子|複数端子)).*(?:lightning|ライトニング)"),
        _title_variation("cable-multi", "複数端子対応", "1本で異なる端子に対応", "充電ケーブル 3in1 本", r"[23]\s*in\s*1|マルチ端子|複数端子"),
    ),
    "毛布": (
        _title_variation("throw-fleece", "フリース", "軽量素材", "フリース 毛布 枚", r"フリース"),
        _title_variation("throw-warm", "厚手", "厚手や二重構造", "毛布 厚手 二枚合わせ 枚", r"厚手|二枚合わせ|2枚合わせ"),
    ),
    "使い捨てカイロ": (
        _title_variation("warmer-stick", "貼るタイプ", "衣類に貼るタイプ", "使い捨てカイロ 貼る 個", r"貼る|貼付"),
        _title_variation("warmer-no-stick", "貼らないタイプ", "ポケットに入れるタイプ", "使い捨てカイロ 貼らない 個", r"貼らない|貼れない"),
    ),
    "レインコート": (
        _title_variation("rain-coat", "コート型", "前開きなどのコート型", "レインコート 防水 前開き 着", r"^(?!.*ポンチョ).*(?:前開き|コート型|レインコート)"),
        _title_variation("rain-poncho", "ポンチョ型", "上からかぶるタイプ", "レインポンチョ 防災 着", r"ポンチョ"),
    ),
    "軍手": (
        _title_variation("gloves-cotton", "綿素材", "滑り止め加工をうたわない綿素材の軍手", "軍手 綿 双", r"^(?!.*(?:滑り止め|すべり止め)).*(?:綿|コットン)"),
        _title_variation("gloves-grip", "滑り止め付き", "物をつかみやすいタイプ", "軍手 滑り止め 双", r"滑り止め|すべり止め"),
    ),
    "タオル": (
        _title_variation("towel-cotton", "綿素材", "綿素材のタオル", "綿 フェイスタオル 枚", r"綿|コットン"),
        _title_variation("towel-quick-dry", "速乾", "速乾仕様", "速乾 タオル 枚", r"速乾"),
    ),
    "救急セット": (
        _title_variation("first-aid-portable", "携帯用", "携行しやすいセット", "救急セット 携帯用 1セット", r"携帯|コンパクト"),
        _title_variation("first-aid-home", "家庭用", "家庭向けのセット", "救急セット 家庭用 1セット", r"家庭|自宅"),
    ),
    "絆創膏": (
        _title_variation("plaster-standard", "標準タイプ", "標準サイズ・一般用途", "絆創膏 標準サイズ 枚", r"^(?!.*防水).*(?:標準|スタンダード|レギュラー|m\s*サイズ)"),
        _title_variation("plaster-waterproof", "防水タイプ", "防水性を明示", "絆創膏 防水 枚", r"防水"),
    ),
    "携帯ラジオ": (
        _title_variation("radio-battery", "乾電池式", "交換可能な乾電池に対応", "携帯ラジオ 乾電池 台", r"乾電池|単[三四34](?:形|電池)"),
        _title_variation("radio-crank", "手回し充電", "手回しで充電可能", "防災 携帯ラジオ 手回し 台", r"手回し|手まわし"),
    ),
    "カセットコンロ": (
        _title_variation("stove-compact", "小型", "収納しやすい小型モデル", "カセットコンロ コンパクト 台", r"小型|コンパクト"),
        _title_variation("stove-windshield", "風防付き", "本体に風よけ機能がある", "イワタニ カセットフー タフまる カセットこんろ 風まる", r"風防|風よけ|風除け|タフまる|風まる"),
    ),
    "カセットガス": (
        _title_variation("gas-standard", "標準タイプ", "一般環境向けのCB缶", "カセットガス CB缶 標準 本", rf"^(?!.*(?:{LOW_TEMPERATURE_GAS})).*(?:カセットガス|カセットボンベ|cb缶)"),
        _title_variation("gas-cold", "低温対応", "低温時の使用に対応", "カセットガス CB缶 低温対応 本", LOW_TEMPERATURE_GAS),
    ),
    "紙皿": (
        _title_variation("plate-flat", "平皿", "取り分け用の平皿", "紙皿 平皿 枚", r"^(?!.*(?:深型|深皿|ボウル)).*(?:平皿|浅型|ペーパープレート|スクエアプレート)"),
        _title_variation("plate-deep", "深皿", "汁気のある食事向け", "紙皿 深皿 枚", r"深皿|深型"),
    ),
    "ラップ": (
        _title_variation("wrap-standard", "食品用", "食品包装用の標準タイプ", "食品用ラップ 本", r"食品用|食品包装|サランラップ|クレラップ"),
    ),
    "乳児用ミルク": (
        _title_variation("infant-milk-powder", "粉ミルク", "乳児用の粉末タイプ", "乳児用 粉ミルク セット", r"粉ミルク|調製粉乳"),
        _title_variation("infant-milk-liquid", "液体ミルク", "乳児用液体タイプ", "乳児用 液体ミルク セット", r"液体ミルク|ほほえみ.*らくらくミルク"),
    ),
    "紙おむつ": (
        _title_variation("infant-diaper-tape", "テープ型", "乳幼児用テープ型", "赤ちゃん 紙おむつ テープ 枚", r"テープ(?:型|タイプ|式|止め|\s*(?:[sml]\s*サイズ|新生児))"),
        _title_variation("infant-diaper-pants", "パンツ型", "乳幼児用パンツ型", "赤ちゃん 紙おむつ パンツ 枚", r"パンツ"),
    ),
    "おしりふき": (
        _title_variation("baby-wipes-thick", "厚手", "厚手シート", "赤ちゃん おしりふき 厚手 枚", r"厚手"),
        _title_variation("baby-wipes-alcohol-free", "ノンアルコール", "アルコール不使用", "赤ちゃん おしりふき ノンアルコール 枚", r"ノンアルコール|アルコール(?:不使用|フリー)"),
    ),
    "哺乳瓶・授乳用品": (
        _title_variation("feeding-plastic", "プラスチック製", "携行しやすい哺乳瓶", "哺乳瓶 セット プラスチック", r"プラスチック|樹脂製|pps[u]"),
        _title_variation("feeding-glass", "ガラス製", "ガラス製の哺乳瓶", "哺乳瓶 セット ガラス製", r"耐熱ガラス|ガラス製"),
    ),
    "介護用品": (
        _title_variation("care-wipe", "清拭用", "身体の清拭に使う用品", "介護 清拭セット", r"清拭|からだふき"),
        _title_variation("care-oral", "口腔ケア用", "口腔ケア用品のセット", "介護 口腔ケアセット", r"口腔ケア"),
    ),
    "大人用おむつ": (
        _title_variation("adult-diaper-tape", "テープ型", "大人用のテープ型", "大人用おむつ テープタイプ 枚", r"テープ(?:型|タイプ|式|止め)"),
        _title_variation("adult-diaper-pants", "パンツ型", "大人用のパンツ型", "大人用おむつ パンツタイプ 枚", ADULT_PANTS),
    ),
    "ペットフード": (
        _title_variation("pet-food-dog", "犬用", "犬用で食数が明記された商品", "犬用 総合栄養食 食分 セット", r"犬用|ドッグフード"),
        _title_variation("pet-food-cat", "猫用", "猫用で食数が明記された商品", "猫用 総合栄養食 食分 セット", r"猫用|キャットフード"),
    ),
    "ペット用飲料水": (
        _title_variation("pet-water", "犬・猫向け飲用水", "対象動物を明記した飲用水", "ペット用 飲料水 犬 猫", r"犬|猫|ペット"),
    ),
    "ペット用トイレ用品": (
        _title_variation("pet-toilet-cat", "猫用トイレセット", "猫向けの持ち出し・備蓄用セット", "猫用 携帯トイレ セット 防災", r"猫用|ネコ用"),
        _title_variation("pet-toilet-dog", "犬用トイレセット", "犬向けの持ち出し・備蓄用セット", "犬用 携帯トイレ セット 防災", r"犬用|イヌ用"),
    ),
    "ペット用キャリー": (
        _title_variation("pet-carrier-soft", "ソフトタイプ", "布・メッシュ等のキャリー", "ペットキャリー ソフト 個", r"ソフト|布製"),
        _title_variation("pet-carrier-hard", "ハードタイプ", "硬い外殻のキャリー", "ペットキャリー ハード 個", r"ハード|樹脂製"),
    ),
})


# 同じ用途でも規格や機能が異なる商品を比較できる枠を設ける。
EXTRA_VARIATIONS = {
    "防災リュック": (
        _title_variation("backpack-capacity", "容量明記", "収納容量が分かるリュック本体", "防災リュック 単品 容量 18L 30L", r"\d+\s*(?:l\b|リットル)"),
        _title_variation("backpack-wheeled", "キャリー対応", "背負うほかに転がせるタイプ", "防災リュック 単品 キャリー付き", r"キャリーリュック|キャリー対応|キャリー機能"),
    ),
    "ウェットティッシュ": (
        _title_variation("wipes-carry", "携帯用", "外出・持ち出し向けの小包装", "ウェットティッシュ 携帯用 10枚", r"携帯|おでかけ|外出|個包装"),
    ),
    "トイレットペーパー": (
        Variation("toilet-paper-household", "家庭向け少量", "12ロール以下の収納しやすい包装",
                  ("トイレットペーパー 4ロール 8ロール 無香料",), lambda f: f["入り数"] <= 12),
    ),
    "マスク": (
        _title_variation("mask-child", "子供用", "子供向けサイズ", "子供用 不織布 マスク 枚", r"子[ど供]も?|キッズ|幼児|園児|小学生"),
        _title_variation("mask-small", "小さめ", "小さめの成人用サイズ", "小さめ 不織布 マスク 枚", r"小さめ|小さ目"),
    ),
    "充電ケーブル": (
        _title_variation("cable-usb-c-lightning", "USB-C to Lightning", "USB-C充電器とLightning端子の機器を接続",
                         "充電ケーブル USB-C Lightning MFi 本", r"^(?!.*(?:[23]\s*in\s*1|マルチ端子|複数端子))(?=.*(?:usb[\s-]*c|type[\s-]*c)).*(?:lightning|ライトニング)"),
        _title_variation("cable-usb-a-lightning", "USB-A to Lightning", "USB-A充電器とLightning端子の機器を接続",
                         "充電ケーブル USB-A Lightning MFi 本", r"^(?!.*(?:[23]\s*in\s*1|マルチ端子|複数端子))(?=.*(?:usb[\s-]*a|type[\s-]*a)).*(?:lightning|ライトニング)"),
    ),
    "レインコート": (
        _title_variation("rain-child", "子供用", "子供向けの雨具", "子供用 レインコート リュック対応", r"キッズ|子[ど供]も?|ジュニア|園児"),
        _title_variation("rain-pack", "リュック対応", "荷物を背負ったまま着用できるタイプ", "レインコート リュック対応", r"リュック(?:対応|可)|ランドセル対応|リュックの上"),
    ),
    "タオル": (
        _title_variation("towel-compact", "携行向け", "軽量・小型・圧縮タイプ", "圧縮タオル 軽量 コンパクト 枚", r"軽量|小型|コンパクト|圧縮"),
    ),
    "カセットコンロ": (
        _title_variation("stove-tabletop", "卓上・薄型", "家庭の食卓や狭い収納に置きやすいタイプ", "卓上 カセットコンロ 薄型", r"卓上|スリム|薄型"),
        _title_variation("stove-output", "高火力・内炎式", "火力または燃焼方式が明記された本体", "カセットコンロ 内炎式 高火力", r"高火力|内炎式"),
    ),
    "ラップ": (
        _title_variation("wrap-household", "家庭向け少量", "家庭で保管しやすい単品・少量入り", "サランラップ クレラップ 1本 2本", r"(?<!\d)[1-4]\s*本(?![\d])"),
    ),
}

for item, variants in EXTRA_VARIATIONS.items():
    VARIATIONS[item] += variants

_CHILD_DIAPER_SIZES = {
    "newborn": ("新生児", r"新生児|お誕生"),
    "s": ("S", r"(?<![a-z])s\s*(?:サイズ|[】〕\]])"),
    "m": ("M", r"(?<![a-z])m\s*(?:サイズ|[】〕\]])"),
    "l": ("L", r"(?<![a-z])l\s*(?:サイズ|[】〕\]])"),
    "big": ("ビッグ", r"ビッグ|big"),
}
for kind, label, pattern, sizes in (
    ("tape", "テープ", "テープ", ("newborn", "s", "m", "l")),
    ("pants", "パンツ", "パンツ", ("s", "m", "l", "big")),
):
    VARIATIONS["紙おむつ"] += tuple(
        _title_variation(f"infant-diaper-{kind}-{size}", f"{label}・{display}", "サイズを明記した乳児用おむつ",
                         f"赤ちゃん おむつ {label} {display} サイズ", rf"(?=.*{pattern}).*(?:{size_pattern})")
        for size in sizes
        for display, size_pattern in (_CHILD_DIAPER_SIZES[size],)
    )

for kind, label, style in (("tape", "テープ", "テープ"), ("pants", "パンツ", ADULT_PANTS)):
    VARIATIONS["大人用おむつ"] += tuple(
        _title_variation(f"adult-diaper-{kind}-{size}", f"{label}・{display}", "サイズを明記した大人用おむつ",
                         f"大人用おむつ {label} {display} サイズ", rf"(?=.*{label}).*(?<![a-z])(?:{pattern})(?![a-z0-9])")
        for size, display, pattern in (("small", "S", "ss|s"), ("medium", "M", "m"), ("large", "L・LL", "l|ll"))
    )

# 目標は目安。最低限の用途を満たした後も、目標未達の枠は追加検索できる。
_EXPANSION_TARGETS = {
    "懐中電灯": (3, 4, 4), "アルミブランケット": (2, 2, 2),
    "防災リュック": (3, 4, 3, 3, 2), "ウェットティッシュ": (2, 2, 2),
    "トイレットペーパー": (2, 2, 2), "ポリ袋": (2, 2, 2, 2, 2),
    "マスク": (3, 3, 2, 2), "手指消毒用品": (3, 2), "生理用品": (2, 3, 3, 2),
    "LEDランタン": (5, 4), "モバイルバッテリー": (4, 5, 4, 4),
    "乾電池": (3, 3, 3, 3), "充電ケーブル": (3, 3, 3, 2, 2, 2),
    "毛布": (2, 3), "使い捨てカイロ": (2, 2), "レインコート": (4, 3, 3, 2),
    "軍手": (2, 3), "タオル": (2, 2, 2), "救急セット": (4, 4),
    "絆創膏": (2, 3), "携帯ラジオ": (4, 5), "カセットコンロ": (3, 3, 3, 2),
    "カセットガス": (3, 2), "紙皿": (2, 3), "ラップ": (4, 2),
    "乳児用ミルク": (2, 3), "紙おむつ": (4, 5, 1, 1, 1, 1, 1, 1, 1, 1),
    "おしりふき": (3, 2), "哺乳瓶・授乳用品": (3, 2), "介護用品": (2, 2),
    "大人用おむつ": (4, 5, 1, 1, 1, 1, 1, 1), "ペット用飲料水": (3,),
    "ペット用トイレ用品": (2, 2), "ペット用キャリー": (3, 3),
}
for item, targets in _EXPANSION_TARGETS.items():
    VARIATIONS[item] = tuple(
        replace(variant, target=target, minimum=1)
        for variant, target in zip(VARIATIONS[item], targets, strict=True)
    )

_FOOD_SEARCH = {
    "主食": (("rice", "アルファ米", 8), ("rice-pack", "パックご飯", 5), ("preserved-bread", "保存パン", 6),
           ("hardtack", "乾パン・クラッカー", 4), ("noodles", "麺類", 4), ("staple-other", "その他の主食", 5)),
    "おかず・スープ": (("retort-side", "レトルト食品", 5), ("fish-meat-can", "肉・魚の缶詰", 5),
                  ("vegetable-side", "野菜のおかず", 4), ("soup-side", "スープ・味噌汁", 8),
                  ("produce-can", "野菜・果物の缶詰", 4)),
    "栄養補助・お菓子": (("yokan", "保存ようかん", 3), ("bars", "栄養補助バー", 3), ("chocolate", "チョコレート", 3),
                   ("snacks", "保存用のお菓子", 3), ("jelly", "ゼリー", 3), ("drinks", "野菜ジュース・栄養補助飲料", 3)),
}
for item, definitions in _FOOD_SEARCH.items():
    VARIATIONS[item] = tuple(
        Variation(f"food-{key}", name, "販売単位の内容量が明確な備蓄食品",
                  (f"非常食 {name.replace('・', ' ')} 食分 セット",),
                  lambda features, label=name: label in features.get("食品の種類", ()), target=target, minimum=1)
        for key, name, target in definitions
    )
    if item == "主食":
        VARIATIONS[item] += (Variation("food-combined", "総合セット", "主食を含む総合セット",
                                      ("非常食 総合セット ご飯 スープ 食分",),
                                      lambda features: features.get("販売形態") == "総合セット", target=7, minimum=1),)


def search_plan(scope, missing=None):
    return [
        {"item": item, "variation_id": variation.id, "variation": variation.name, "keyword": keyword}
        for item, variations in scope.items()
        for variation in variations
        if not variation.supplemental and (missing is None or variation.id in missing)
        for keyword in variation.keywords
    ]
