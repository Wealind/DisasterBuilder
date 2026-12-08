# Disaster Builderのデプロイ

対象は `mybuildia` の `mybuildia-server`。本番作業は承認された範囲で実施する。VMと管理接続の準備は [サーバー構築手順](mybuildia-server.md) を参照する。

## 初回と通常更新

開発PCのリポジトリ直下で実行する。IAPトンネルを開き、`ssh.exe mybuildia-server hostname` で接続先を確認してからデプロイする。

```powershell
# 別のPowerShellで開いたままにする
gcloud.cmd compute start-iap-tunnel mybuildia-server 22 --local-host-port=127.0.0.1:22022 --zone=us-west1-b --project=mybuildia --account=mybuildia@gmail.com

# 初回のみ。ローカルPostgreSQLが起動していることを確認する
.\ops\publish-disaster-builder.ps1 -InitializeCatalog

# 通常更新。既存の本番DBと認証情報を使う
.\ops\publish-disaster-builder.ps1
```

リリースには追跡対象の `app/` の作業ツリー、`requirements.txt`、収集商品の正本 `data/amazon/products.json` と選定結果 `data/amazon/selection.json` を含める。作業ツリーと商品ファイルを公開対象の版に揃えてから実行する。ローカルの `.env`、venv、検証アーカイブとブラウザの在庫データは転送対象外。通常更新ではDBの商品行を更新しないため、商品ファイルとDBの内容を合わせて更新したい場合は別途承認された商品更新工程で行う。

初回のエクスポートはローカルDBを読み取り専用のトランザクションで読み取る。IDを保持してカテゴリ、品目、ASIN付き商品、食品構成を移し、ASINのない開発用商品を除外する。保存期間と選定情報は上記の商品ファイルで移す。インポートは本番 `disaster_builder` の専用ユーザーでトランザクション実行され、既に別のデータがある場合は中断する。

本番ルートは `/opt/mybuildia/disaster-builder`。初回はサービス専用LinuxユーザーとPostgreSQLロール `disaster_builder_app` を作成し、本番サーバー上で生成した認証情報を権限0640の `.env` に保存する。リリースごとにvenvを作成し、`current` を切り替える。単一ワーカーの再起動中は一時的に502が返る。リリース後のヘルスチェックに失敗した場合は、既存リリースがあれば切り戻す。

## SSHトンネルでのアプリ確認

プレビュー用のNginxは `127.0.0.1:8080`、FastAPIは `127.0.0.1:8000` で待ち受ける。仮想ホストは `sites-available/disaster-builder`。SSHトンネルを開いた状態で、別のPowerShellから次を実行する。

```powershell
ssh.exe -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18080:127.0.0.1:8080 mybuildia-server
```

開発PCのブラウザで `http://127.0.0.1:18080/` を表示する。一般公開前の外部向けHTTPSは準備中ページを返す。SEO用のcanonicalやOGPは `PUBLIC_SITE_URL` に設定した本番URLを使う。

```powershell
curl.exe --fail http://127.0.0.1:18080/health
ssh.exe mybuildia-server 'systemctl is-active disaster-builder nginx postgresql@16-main; systemctl is-enabled disaster-builder; free -m; swapon --show; df -h /; uptime'
ssh.exe mybuildia-server 'sudo journalctl -u disaster-builder -n 40 --no-pager'
```

リリース切り戻しは、VMで `current` を既存リリースに差し替えて `sudo systemctl restart disaster-builder` を実行し、同じヘルスチェックで検証する。リリース切り戻しにDBの上書きは含まれない。

## 公開用HTTPSと準備中ページ

再構築時は、公開DNSで `disaster.mybuildia.com` のAレコードが現在の固定IPv4を指すことを確認する。今回のアドレスは `35.212.134.30`。ACME HTTP-01とHTTPSのため、対象VMでTCP 80と443を利用する。IAPトンネルを開き、リポジトリのルートから以下を実行する。 [Let's EncryptのHTTP-01](https://letsencrypt.org/docs/challenge-types/)

```powershell
Resolve-DnsName disaster.mybuildia.com -Type A -Server 1.1.1.1 -DnsOnly
Resolve-DnsName disaster.mybuildia.com -Type A -Server 8.8.8.8 -DnsOnly
scp.exe ops/setup-disaster-https.sh mybuildia-server:setup-disaster-https.sh
ssh.exe mybuildia-server 'sudo bash ~/setup-disaster-https.sh'
```

スクリプトは正式公開前の再構築用。UbuntuのCertbotパッケージを使い、認証用webrootを `/var/www/disaster-builder-acme` に設定してLet's Encryptの証明書を取得する。ACMEアカウントは連絡先メールを登録せずに作成する。証明書は `/etc/letsencrypt/live/disaster.mybuildia.com/` に置かれる。

公開用のNginx設定は `sites-available/disaster-builder-public`。HTTPのACMEパスはwebrootから配信し、それ以外は同じパス・クエリを維持してHTTPSへ301で転送する。準備中モードのHTTPSは503で応答し、`X-Robots-Tag: noindex, nofollow` と `Retry-After: 3600` を付ける。正式公開後の切り戻し・復旧には下記のモード切り替えを使う。

自動更新はUbuntuの `certbot.timer` が担当する。対象証明書の更新後は `/etc/letsencrypt/renewal-hooks/deploy/50-disaster-builder-nginx` がNginxの設定を検証して再読込する。

```powershell
ssh.exe mybuildia-server 'sudo certbot renew --cert-name disaster.mybuildia.com --dry-run --run-deploy-hooks --no-random-sleep-on-renew'
ssh.exe mybuildia-server 'systemctl list-timers certbot.timer --all; sudo nginx -t'
curl.exe -I 'http://disaster.mybuildia.com/'
curl.exe -I 'https://disaster.mybuildia.com/'
```

HTTPで301、HTTPSで証明書検証に成功し、準備中モードでは503、公開モードでは200となることを確認する。SSH転送先の `/health` では両モードとも200を確認する。

## 一般公開と準備中ページへの切り戻し

2026-12-08に `https://disaster.mybuildia.com/` を一般公開した。外部HTTPSからトップとヘルスチェック、主要画面の操作、代表Amazonリンク、サイトマップ・robots.txtを確認した。公開前後でリリースと商品DBの照合値は一致した。

切り替えコマンドは本番VMの `/usr/local/sbin/disaster-builder-public-mode` に設置済み。再構築時は `ops/disaster-builder-public-mode.sh` をroot所有・権限0755で同パスにインストールする。モード切り替えでは公開HTTPS仮想ホストのincludeを差し替え、Nginxの設定検証後に再読込する。公開モードはFastAPIのループバックポートへ転送し、HTTPSのスキームをアプリへ渡す。

```powershell
# 正式公開または復旧
ssh.exe mybuildia-server 'sudo /usr/local/sbin/disaster-builder-public-mode live'
curl.exe -I 'https://disaster.mybuildia.com/'
curl.exe --fail 'https://disaster.mybuildia.com/health'

# 問題発生時は準備中へ切り戻す
ssh.exe mybuildia-server 'sudo /usr/local/sbin/disaster-builder-public-mode maintenance'
curl.exe -I 'https://disaster.mybuildia.com/'
```

公開モードでは主要ページ・サイトマップ・robots.txtが200を返し、準備中の `X-Robots-Tag` は付かない。購入リストはページのrobotsメタで `noindex` を維持する。準備中モードでは外部から503と準備中ページが返る。HTTP→HTTPS転送、証明書更新とSSHプレビューはどちらのモードでも利用できる。

## 商品情報の月次更新

Windowsのタスク名は `Disaster Builder Product Refresh`。毎月第2月曜日10:00 JSTに開始する。変更後の初回予定は2026-12-14 10:00 JST。予定時刻を逃した場合は実行可能になってから開始する。開発PCで `hisaki` ユーザーがサインインしている間は、画面をロックしても操作せずに動作する。サインアウト中の実行が必要な場合は、タスクの資格情報をWindows側で別途設定し、同じユーザープロファイルのgcloud認証・SSH鍵・ローカルDB接続を検証する。

```powershell
# 初回または受信側を再構築する場合は、先に既存の管理用IAPトンネルを開く
scp.exe ops/disaster-product-refresh.sh mybuildia-server:disaster-product-refresh.sh
ssh.exe mybuildia-server 'sudo install -m 0755 -o root -g root ~/disaster-product-refresh.sh /usr/local/sbin/disaster-product-refresh'

# gcloud認証と既存SSH設定を持つユーザーでタスクを登録する
.\ops\register-product-refresh-task.ps1
Get-ScheduledTaskInfo -TaskName 'Disaster Builder Product Refresh'
```

登録済みのタスクのトリガーだけを再設定する場合は `.\ops\register-product-refresh-task.ps1 -UpdateScheduleOnly` を実行する。

ジョブはローカルDBとAmazon.co.jpを使って収集・検証した後、`mybuildia` の指定アカウントでIAPを自動接続する。専用の一時待受 `127.0.0.1:22024` からホスト鍵を照合し、更新ファイルをSSHの標準入力で送る。処理後はジョブが起動したIAPプロセスだけを停止する。受信処理は現在のリリースのCLIを専用OSユーザーで起動し、デプロイと同じ排他ロックの下で検証とDB反映を行う。本番からAmazonへの通信は行わない。CAPTCHAとアクセス制限を検知した場合は収集を中断する。一時的な個別取得失敗は、その商品の既存値を維持する。

ローカルの `data/amazon/archive/` に更新ファイル、`product-refresh.log`、タスクのトランスクリプトとIAPログを保存する。本番のJSON Linesログは `/var/lib/disaster-builder/product-refresh/logs/product-refresh.log`。タスク失敗時は終了コード1とイベントビューアーの `Windows PowerShell` ログ（ソース `PowerShell`、イベントID `49101`）を確認する。通知本文はイベントの「詳細」に記録される。外部通知を使う場合は開発PCの `.env` に `PRODUCT_REFRESH_ALERT_WEBHOOK` を設定し、到達確認を行う。

```powershell
# 取得済みファイルを再送する場合。作成から7日以内に限る
.\ops\run-product-refresh.ps1 -Package data/amazon/archive/refresh-対象ファイル.json
```

送信中に接続が切れた場合は本番ログを確認してから同じファイルを再送する。反映済みのファイルは再検証され、二重更新されない。国内DBと商品正本・選定結果の同期は本番から成功応答を受けた後に実施する。
