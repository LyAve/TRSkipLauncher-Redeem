# @//author/ 落羽<vae.ave7@gmail.com>
# ============================================================
#  ASCII-ONLY PowerShell entry.
#  Uses the bundled Python runtime; no system Python needed.
#  All Traditional Chinese text is printed by tr_launch.py.
#  Run:  powershell -ExecutionPolicy Bypass -File .\Launch.ps1
# ============================================================
$ErrorActionPreference = 'Continue'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONIOENCODING = 'utf-8'
$py  = Join-Path $PSScriptRoot 'runtime\python.exe'
$app = Join-Path $PSScriptRoot 'tr_launch.py'

if (-not (Test-Path -LiteralPath $py)) {
    Write-Host ''
    Write-Host '  [ERROR] runtime\python.exe not found.'
    Write-Host '  Extract the WHOLE folder, not just a single file.'
    Write-Host ''
    Read-Host 'Press Enter to close'
    exit 1
}

if ($args.Count -gt 0) { & $py $app menu $args[0] } else { & $py $app menu }
$rc = $LASTEXITCODE
if ($rc -ne 0) {
    & $py $app error $rc
    Read-Host 'Press Enter to close'
}
exit $rc
