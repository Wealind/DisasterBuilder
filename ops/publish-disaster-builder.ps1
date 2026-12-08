param([switch]$InitializeCatalog)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$tempDir = Join-Path ([IO.Path]::GetTempPath()) ('disaster-builder-' + [guid]::NewGuid().ToString('N'))
$bundle = Join-Path $tempDir 'release.tar.gz'
$catalog = Join-Path $tempDir 'catalog.json'
$sshHost = 'mybuildia-server'
$remoteDir = $null

New-Item -ItemType Directory -Path $tempDir | Out-Null
Push-Location $repo
try {
    $python = Join-Path $repo 'venv/Scripts/python.exe'
    @'
import subprocess
import sys
import tarfile
from pathlib import Path

repo = Path.cwd()
tracked_app = subprocess.check_output(
    ["git", "-c", f"safe.directory={repo.as_posix()}", "ls-files", "-z", "app"]
).decode("utf-8").split("\0")
files = [name for name in tracked_app if name] + [
    "app/templates/analytics.html",
    "app/templates/analytics_frame.html",
    "requirements.txt",
    "data/amazon/products.json",
    "data/amazon/selection.json",
    "ops/catalog-transfer.py",
]
with tarfile.open(sys.argv[1], "w:gz") as archive:
    for name in dict.fromkeys(files):
        path = repo / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular release file: {name}")
        archive.add(path, arcname=name, recursive=False)
'@ | & $python - $bundle
    if ($LASTEXITCODE -ne 0) { throw 'Release packaging failed.' }

    if ($InitializeCatalog) {
        $priorPythonPath = $env:PYTHONPATH
        try {
            $env:PYTHONPATH = $repo
            & $python ops/catalog-transfer.py export $catalog
            if ($LASTEXITCODE -ne 0) { throw 'Catalog export failed.' }
        } finally {
            $env:PYTHONPATH = $priorPythonPath
        }
    }

    $remoteDir = ssh.exe $sshHost 'mktemp -d /tmp/disaster-builder-release.XXXXXXXX'
    if ($LASTEXITCODE -ne 0 -or $remoteDir -notmatch '^/tmp/disaster-builder-release\.[A-Za-z0-9]{8}$') {
        throw 'Could not create a staging directory on mybuildia-server.'
    }
    $upload = @($bundle, 'ops/deploy-disaster-builder.sh')
    $catalogArg = ''
    if ($InitializeCatalog) {
        $upload += $catalog
        $catalogArg = " $remoteDir/catalog.json"
    }
    scp.exe -q @upload "${sshHost}:${remoteDir}/"
    if ($LASTEXITCODE -ne 0) { throw 'Release transfer failed.' }
    ssh.exe $sshHost "sudo -n bash $remoteDir/deploy-disaster-builder.sh $remoteDir/release.tar.gz$catalogArg"
    if ($LASTEXITCODE -ne 0) { throw 'Server deployment failed.' }
} finally {
    if ($remoteDir -match '^/tmp/disaster-builder-release\.[A-Za-z0-9]{8}$') {
        ssh.exe $sshHost "rm -f $remoteDir/release.tar.gz $remoteDir/deploy-disaster-builder.sh $remoteDir/catalog.json; rmdir $remoteDir"
    }
    foreach ($file in @($bundle, $catalog)) {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
    Remove-Item -LiteralPath $tempDir
    Pop-Location
}
