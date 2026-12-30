param([switch]$Rebuild)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1'
$env:PIP_DISABLE_PIP_VERSION_CHECK='1'
$env:PIP_CACHE_DIR=Join-Path $PSScriptRoot '.cache\pip'
$env:npm_config_cache=Join-Path $PSScriptRoot '.cache\npm'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
function Assert-LabExit([string] $step) {
    if ($LASTEXITCODE -ne 0) { throw "Failed: $step (exit code $LASTEXITCODE)" }
}
if (-not (Test-Path -LiteralPath $python)) {
    & py -3.13 -m venv .venv
    Assert-LabExit 'Python 3.13 virtual environment'
}
& $python -m pip install --disable-pip-version-check -r requirements.txt
Assert-LabExit 'Python dependencies'
& $python scripts/install.py lc0 t1
Assert-LabExit 'Lc0 and T1'
& $python -m backend.doctor --only t1
Assert-LabExit 'T1 CUDA search'
& $python scripts/install.py stockfish fastchess t512 bt3 bt4
Assert-LabExit 'remaining official engines and models'
& $python scripts/pieces.py
Assert-LabExit 'local vector assets'
Push-Location -LiteralPath (Join-Path $PSScriptRoot 'frontend')
try {
    $hash=(Get-FileHash -LiteralPath 'package-lock.json').Hash
    $stamp='node_modules\.lab-install'
    if ($Rebuild -or -not (Test-Path -LiteralPath 'node_modules\.bin\vite.cmd') -or -not (Test-Path -LiteralPath $stamp) -or ((Get-Content -LiteralPath $stamp -Raw).Trim() -ne $hash)) {
        & npm.cmd ci --no-audit --no-fund --ignore-scripts
        Assert-LabExit 'local npm packages'
        Set-Content -LiteralPath $stamp -Value $hash -Encoding ASCII
    }
    & npm.cmd run check
    Assert-LabExit 'TypeScript'
    & npm.cmd run build
    Assert-LabExit 'web build'
} finally { Pop-Location }
& $python -m backend.doctor --startup
Assert-LabExit 'hardware and engine checks'
Write-Host 'Ready. Double-click start.bat.'
