$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$VenvPath = Join-Path $ProjectRoot ".venv-release"
$Python = Join-Path $VenvPath "Scripts\python.exe"

if (-not (Test-Path $Python)) {
    py -3 -m venv $VenvPath
}

& $Python -m pip install --upgrade pip pyinstaller
& $Python -m PyInstaller --clean --noconfirm "$ProjectRoot\release\windows\InfiniteAI.spec"

Write-Host "Launcher built at $ProjectRoot\dist\InfiniteAI.exe"
