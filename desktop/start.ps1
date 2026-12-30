param([ValidateRange(1024,65535)][int]$Port=8765,[switch]$NoBrowser)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Missing virtual environment. Run setup.ps1' }
$url="http://127.0.0.1:$Port/"
try { $found=Invoke-RestMethod -Uri ($url+'api/status') -TimeoutSec 2 -Method Get } catch { $found=$null }
if ($found -and $found.port_name -eq 'Chessformer Lab' -and $found.root -eq $PSScriptRoot) {
    Write-Host "Already running at $url"
    if (-not $NoBrowser) { Start-Process -FilePath $url }
    exit 0
}
& $python -m backend.doctor --startup --require-free --port $Port
if ($LASTEXITCODE -ne 0) { throw 'Startup checks failed. Check logs or try -Port 8766. For missing components run setup.ps1.' }
$extra=@()
if (-not $NoBrowser) { $extra+='--open' }
& $python -m backend.serve --port $Port @extra
exit $LASTEXITCODE
