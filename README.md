# DisasterBuilder

## 公開URLの設定

`.env` の `PUBLIC_SITE_URL` に公開サイトのオリジンを設定します。未設定時は
`https://disaster.mybuildia.com` を使用します。canonical、OGP、構造化データ、
sitemap.xml、robots.txt がこの設定を参照します。

GA4を使う場合は本番の `.env` に `GA4_MEASUREMENT_ID` を設定します。
タグは `PUBLIC_SITE_URL` と同じオリジンのHTTPSページでのみ配信します。

## Amazon 商品の収集と選定

仮想環境で依存関係をセットアップします。Chromium は収集を実行する場合に必要です。

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
```

```powershell
# 不足バリエーションと検索計画を表示
python -m app.import_amazon_products --plan

# 不足分、指定品目、指定バリエーションをそれぞれ収集
python -m app.import_amazon_products --missing-only
python -m app.import_amazon_products --item "非常食"
python -m app.import_amazon_products --variation food-bread

# 選定結果を保存し、内容を確認してから明示的に DB へ登録
python -m app.import_amazon_products --select
python -m app.import_amazon_products --apply

# 標準の選定結果から指定品目だけを DB に登録
python -m app.import_amazon_products --apply --item "ウェットティッシュ"

# --item を繰り返して収集・登録の対象を指定
python -m app.import_amazon_products --missing-only --item "ポリ袋" --item "乾電池"
```

引数なしでは全対象品目を収集します。結果は既存データへ ASIN 単位で統合します。アクセス制限時は中断し、取得済みデータ・中断理由・未実行の検索を保存します。計画表示と選定は外部アクセスなしで実行でき、`--plan` はファイルにも書き込みません。

`--apply` は既存の DB 設定と保存済みの標準選定結果を使用します。`--apply --item` は標準の選定結果全体の整合性を確認し、指定した品目だけを登録します。商品データやバリエーション定義を変更した場合は `--select` で選定を再生成します。品目・バリエーション・入力ファイルを指定した選定では、検証用の `--output` を指定してください。アフィリエイトタグは `AMAZON_ASSOCIATE_TAG` で設定します。

### 選定基準

バリエーションごとに目標数を設定し、価格・単価を順位付けに使わず、適合条件と商品特性の違いで選定します。同点では ASIN 順で確定します。複数バリエーションに適合する ASIN は1商品として保存します。飲料水の少量・大容量は用途別の枠として扱い、非常食・携帯トイレの同一シリーズは容量違いで枠を増やしません。

非常食の目安はアルファ米・ご飯類5～7、保存パン3～5、レトルト・おかず4～6、調理不要3～5、栄養補助食品・お菓子3～5、スープ・汁物2～3、総合セット4～6、超長期保存1～3です。1商品が複数の枠を兼ねることがあります。検索計画は目安の下限に届いていない食事向けの枠を対象とします。包装表記が確認できたお菓子は `supplemental_selected` に保存し、必要食数の集計と DB 登録の対象から外します。主食を伴わないスープ・おかずは補助食品候補として扱います。販売単位とメーカー・販売元の仕様を照合できた食事商品は、食数と確認元を正本の `meal_verification` に記録できます。

### ファイル構成

| パス | 用途 |
|---|---|
| `app/import_amazon_products.py` | CLI の入口 |
| `app/products/` | 取得、数量解析、選定、バリエーション定義、DB 登録 |
| `data/amazon/products.json` | 商品情報の正本。ASIN、収集元、取得日時、価格の取得状況を保存 |
| `data/amazon/selection.json` | 選定・確認用のスナップショット。商品明細は ASIN で参照 |
| `data/amazon/archive/` | 過去の収集・選定結果、検証データ |

標準データの場所はプロジェクトルート基準です。旧形式 JSON の読み込みには `--input` を使い、複数ファイルも指定できます。`--output` は標準データと分けて検証結果を保存する場合に使います。

```powershell
python -m app.import_amazon_products --select --input data/amazon/archive/amazon_products_20261128.json --output data/amazon/archive/selection_check.json
```

取得日時の記録がない旧データは `null` を保持します。価格の取得に失敗した場合は最後に取得した有効な価格とその日時を保持し、最新の価格取得状況を別に記録します。販売終了は明示情報がある場合に区別します。運用 JSON とアーカイブは Git 管理対象外です。収集・選定・登録は同時実行せず、順に実行してください。

### 国内PCからの月次商品更新

本番 `mybuildia-server` でのタスク登録、IAP接続、障害時の操作は [運用手順](ops/deploy-disaster-builder.md#商品情報の月次更新) を参照してください。以下のコマンドはCLIを個別に実行する場合の説明です。

国内PCでローカルDBの有効なASINを起点に、Amazon.co.jpの商品詳細から価格・画像URL・販売状況を取得します。検索収集と同じ60秒間隔で動くため、約380件では6時間強かかります。国内PCのタスクは毎月第2月曜日10:00 JSTに開始します。

国内PCの `.env` に更新用SSH接続先 `PRODUCT_REFRESH_SSH_TARGET`（例 `deploy@production`）と本番アプリの絶対パス `PRODUCT_REFRESH_REMOTE_ROOT`（例 `/srv/disaster-builder`）を設定します。SSH鍵と本番ホスト鍵を事前に登録し、本番の `venv/bin/python` とDB接続設定を用意します。通知先のHTTPS Webhook URLは `PRODUCT_REFRESH_ALERT_WEBHOOK` で設定します。WebhookにはJSONで処理モード、実行ID、結果を送ります。

```powershell
$productRefreshFile = 'data/amazon/archive/refresh-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.json'
venv/Scripts/python.exe -m app.import_amazon_products --refresh $productRefreshFile
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
venv/Scripts/python.exe -m app.import_amazon_products --refresh-check $productRefreshFile
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
venv/Scripts/python.exe -m app.import_amazon_products --refresh-publish $productRefreshFile
exit $LASTEXITCODE
```

| 商品ページの結果 | 処理 |
| --- | --- |
| 購入可能 | 確認できた価格・画像URLだけを更新 |
| 一時的な在庫切れ | 観測状態を記録し、最後の価格・画像・登録状態を保持 |
| 通信失敗、HTTP 404、別ASIN、販売状態が不明 | 再確認として記録し、該当商品のDB値を保持 |
| 対象ASINの商品ページで販売終了を明示 | 新規購入候補から除外。保存済み購入予定の表示・削除・到着登録と所有記録を維持 |
| CAPTCHA・アクセス制限 | 収集を中断し、転送用ファイルを生成せずに通知 |

転送は国内PCからSCPで行い、本番側でチェックサム、作成日時、ASIN、既存の商品ID・品目IDと更新前の値を照合します。検証後の反映は一つのDBトランザクションで行います。本番側の `--refresh-check` と `--refresh-apply` はAmazonに接続しません。国内と本番の初期DBでは同じASINに同じ商品ID・品目IDを割り当ててください。本番反映の成功後に国内DB、`products.json`、選定スナップショットの照合情報を同期します。販売終了後の商品を再開する場合は、販売再開を確認して個別に扱います。

収集の一部に再確認が必要な場合は `warning` としてログ・通知に記録し、確認できた項目だけを反映できます。ファイル異常、DB不整合、DB反映失敗では反映を行わず、既存値を保持します。SSHの応答を受け取れなかった場合は本番ログを確認し、有効期限内の同一ファイルで再実行できます。反映済みの場合は二重更新しません。ファイルの有効期間は作成から7日です。

ログの保存先は `data/amazon/archive/product-refresh.log` です。国内PCと本番のそれぞれにJSON Linesで記録し、`--refresh-log` で変更できます。通知先が未設定または到達不能の場合も、ログ・標準出力または標準エラーに結果が残ります。公開環境の構築時にタスクの終了コードとログを監視し、Webhookの到達を確認してください。
