# myBuildia 本番サーバーの再構築

対象は GCP プロジェクト `mybuildia` と認証アカウント `mybuildia@gmail.com`。リソース作成前に承認を確認する。固定外部IPv4には割り当て状態に応じた料金が適用される。以下は Windows PowerShell 用。各コマンドの結果を確認し、失敗した場合は原因を解決してから進む。既存リソースがある場合は同名リソースの設定を照合し、未実施の工程から再開する。

## VPC、固定IP、VM

```powershell
$target = @('--project=mybuildia', '--account=mybuildia@gmail.com')
$region = 'us-west1'
$zone = 'us-west1-b'
gcloud.cmd services enable compute.googleapis.com iap.googleapis.com oslogin.googleapis.com @target
gcloud.cmd compute networks create mybuildia-vpc --subnet-mode=custom @target
gcloud.cmd compute networks subnets create mybuildia-us-west1 --network=mybuildia-vpc --region=$region --range=10.42.0.0/24 @target
gcloud.cmd compute firewall-rules create mybuildia-allow-iap-ssh --network=mybuildia-vpc --direction=INGRESS --allow=tcp:22 --source-ranges=35.235.240.0/20 --target-tags=mybuildia-server @target
gcloud.cmd compute firewall-rules create mybuildia-allow-web --network=mybuildia-vpc --direction=INGRESS '--allow=tcp:80,tcp:443' --source-ranges=0.0.0.0/0 --target-tags=mybuildia-server @target
gcloud.cmd compute addresses create mybuildia-server-ip --region=$region --network-tier=STANDARD @target
$ip = gcloud.cmd compute addresses describe mybuildia-server-ip --region=$region '--format=value(address)' @target
if ($LASTEXITCODE -ne 0 -or $ip -notmatch '^\d{1,3}(\.\d{1,3}){3}$') { throw '固定IPv4を確認してください。' }
gcloud.cmd compute instances create mybuildia-server --zone=$zone --machine-type=e2-micro --provisioning-model=STANDARD --subnet=mybuildia-us-west1 --network-tier=STANDARD "--address=$ip" --image-project=ubuntu-os-cloud --image-family=ubuntu-2404-lts-amd64 --boot-disk-type=pd-standard --boot-disk-size=30GB --tags=mybuildia-server --metadata=enable-oslogin=TRUE --no-service-account --no-scopes @target
```

OS LoginとIAPを使い、管理者に必要な IAM 権限を付与する。新たに接続を許可する場合は対象VM向けの `roles/iap.tunnelResourceAccessor` と、管理者には `roles/compute.osAdminLogin` を使用する。SSHの受信元はIAPのアドレス範囲に限定する。 [IAP TCP転送](https://docs.cloud.google.com/iap/docs/using-tcp-forwarding)

## Ubuntuのセットアップ

専用SSH鍵を準備する。gcloud 415.0.0同梱のPuTTYで接続できない場合も、下記の `--dry-run` で鍵とOS Loginユーザーを準備し、IAPのループバック転送経由でWindows OpenSSHを使用できる。

```powershell
$target = @('--project=mybuildia', '--account=mybuildia@gmail.com')
gcloud.cmd compute ssh mybuildia-server --zone=us-west1-b --tunnel-through-iap "--ssh-key-file=$env:USERPROFILE\.ssh\mybuildia_compute" --dry-run --quiet @target
gcloud.cmd compute instances describe mybuildia-server --zone=us-west1-b '--format=value(id)' @target
```

表示された接続コマンドの `@compute.<VM_ID>` の前がOS Loginユーザー名。下記のIAPトンネルとSSH設定を用意し、初回は対象VMのSSHホスト鍵を登録してから、リポジトリルートで次を実行する。

```powershell
ssh.exe -o StrictHostKeyChecking=accept-new mybuildia-server 'hostname; sudo -n true'
scp.exe ops/bootstrap-mybuildia.sh mybuildia-server:bootstrap-mybuildia.sh
ssh.exe mybuildia-server 'sudo bash ~/bootstrap-mybuildia.sh'
```

`/run/reboot-required` がある場合は更新完了後に再起動し、SSH再接続後に設定の永続化を確認する。

```bash
free -h
swapon --show
df -h /
python3 --version
sudo pg_lsclusters
sudo -u postgres psql -Atc "select name, setting, unit from pg_settings where name in ('listen_addresses','shared_buffers','max_connections','work_mem');"
sudo nginx -t
systemctl is-active postgresql@16-main nginx
sudo ss -lntp
```

## VS Code Remote - SSH

Windowsで Remote - SSH 拡張機能を有効にし、下記のIAPトンネルを PowerShell で開いたままにする。ローカルの待ち受けはループバックに限定する。

```powershell
gcloud.cmd compute start-iap-tunnel mybuildia-server 22 --local-host-port=127.0.0.1:22022 --zone=us-west1-b --project=mybuildia --account=mybuildia@gmail.com
```

SSH設定に次のホストを追加する。現在のOS Loginユーザーは `mybuildia_gmail_com`。 `VM_ID` には `instances describe` で得たIDを入れる。再構築するとVM IDが変わるため更新する。

```sshconfig
Host mybuildia-server
    HostName 127.0.0.1
    Port 22022
    User OS_LOGIN_USERNAME
    IdentityFile ~/.ssh/mybuildia_compute
    IdentitiesOnly yes
    HostKeyAlias compute.VM_ID
    StrictHostKeyChecking yes
    BatchMode yes
```

`ssh mybuildia-server` で接続を確認し、VS Code の `Remote-SSH: Connect to Host...` から `mybuildia-server` を選択する。Remote - SSH Server の初回導入時はメモリ消費に留意し、1 GBのVMでは不要なリモート拡張を導入しない。 [VS Code Remote - SSH](https://code.visualstudio.com/docs/remote/ssh)

開発PCには `%LOCALAPPDATA%\myBuildia-VSCode` を作成し、専用設定で `remote.SSH.useLocalServer` を有効化、`remote.SSH.connectTimeout` を45秒に設定した。拡張機能は既存のフォルダーを参照する。通常のVS Code設定で接続初期化がタイムアウトする場合は、この専用設定で起動する。

```powershell
code.cmd --user-data-dir "$env:LOCALAPPDATA\myBuildia-VSCode" --extensions-dir "$env:USERPROFILE\.vscode\extensions" --folder-uri 'vscode-remote://ssh-remote+mybuildia-server/home/mybuildia_gmail_com'
```
