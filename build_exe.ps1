$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $projectRoot

python -m PyInstaller --noconfirm --clean session_manager.spec

$builtExe = Get-ChildItem -LiteralPath (Join-Path $projectRoot "dist") -Filter "*.exe" |
    Select-Object -First 1
if (-not $builtExe) {
    throw "EXE build failed: no executable was created in dist."
}

$releaseDir = Join-Path $projectRoot "release"
New-Item -ItemType Directory -Path $releaseDir -Force | Out-Null
$releaseExe = Join-Path $releaseDir "MiMo-Code-Session-Manager.exe"
Copy-Item -LiteralPath $builtExe.FullName -Destination $releaseExe -Force

Write-Host "Built: $releaseExe"
