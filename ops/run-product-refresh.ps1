param([string]$Package)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$archive = Join-Path $repo 'data/amazon/archive'
$python = Join-Path $repo 'venv/Scripts/python.exe'
$port = 22024
$tunnel = $null
$jobLock = $null
$startedLogging = $false
$result = 0
$stamp = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8)

function Invoke-Refresh {
    & $python -m app.import_amazon_products @args
    if ($LASTEXITCODE -ne 0) { throw "商品更新CLIが終了コード $LASTEXITCODE を返しました。" }
}

Push-Location $repo
try {
    New-Item -Path $archive -ItemType Directory -Force | Out-Null
    $jobLock = [IO.File]::Open((Join-Path $archive 'product-refresh.lock'), 'OpenOrCreate', 'Write', 'None')
    Start-Transcript -LiteralPath (Join-Path $archive "product-refresh-task-$stamp.log") | Out-Null
    $startedLogging = $true
    $env:PYTHONUTF8 = '1'
    if (!$Package) {
        $Package = Join-Path $archive "refresh-$stamp.json"
        Invoke-Refresh --refresh $Package
    }
    $Package = (Resolve-Path -LiteralPath $Package).Path
    Invoke-Refresh --refresh-check $Package

    $gcloud = (Get-Command gcloud.cmd -ErrorAction SilentlyContinue).Source
    if (!$gcloud) { $gcloud = Join-Path $env:LOCALAPPDATA 'Google/Cloud SDK/google-cloud-sdk/bin/gcloud.cmd' }
    if (!(Test-Path -LiteralPath $gcloud)) { throw 'gcloud.cmd が見つかりません。' }
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
        throw "IAP用ローカルポート $port が使用中です。"
    }
    $env:CLOUDSDK_CORE_DISABLE_PROMPTS = 'true'
    $env:CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK = 'true'
    $arguments = '/d /s /c ""{0}" compute start-iap-tunnel mybuildia-server 22 --local-host-port=127.0.0.1:{1} --zone=us-west1-b --project=mybuildia --account=mybuildia@gmail.com --quiet"' -f $gcloud, $port
    $processOptions = @{
        FilePath = $env:ComSpec
        ArgumentList = $arguments
        WindowStyle = 'Hidden'
        PassThru = $true
        RedirectStandardOutput = Join-Path $archive "iap-$stamp.out.log"
        RedirectStandardError = Join-Path $archive "iap-$stamp.err.log"
    }
    $tunnel = Start-Process @processOptions
    $ready = $false
    for ($attempt = 0; $attempt -lt 45 -and !$tunnel.HasExited; $attempt++) {
        if (Get-NetTCPConnection -State Listen -LocalPort $port -LocalAddress 127.0.0.1 -ErrorAction SilentlyContinue) {
            $ready = $true
            break
        }
        Start-Sleep -Seconds 1
    }
    if (!$ready) { throw "IAP接続に失敗しました。ログ識別子 $stamp" }
    $env:PRODUCT_REFRESH_SSH_TARGET = 'mybuildia-server'
    $env:PRODUCT_REFRESH_REMOTE_ROOT = '/opt/mybuildia/disaster-builder/current'
    $env:PRODUCT_REFRESH_IAP_PORT = [string]$port
    Invoke-Refresh --refresh-publish $Package
} catch {
    $result = 1
    $message = "Disaster Builderの商品更新が失敗しました。実行 $stamp。$($_.Exception.Message)"
    Write-Host $message
    try {
        Write-EventLog -LogName 'Windows PowerShell' -Source PowerShell -EntryType Error -EventId 49101 -Message $message
    } catch {
        Write-Host 'Windowsイベントの記録に失敗しました。'
    }
} finally {
    if ($tunnel -and !$tunnel.HasExited) {
        & taskkill.exe /PID $tunnel.Id /T /F | Out-Host
    }
    if ($startedLogging) { Stop-Transcript | Out-Null }
    if ($jobLock) { $jobLock.Dispose() }
    Pop-Location
}
exit $result
