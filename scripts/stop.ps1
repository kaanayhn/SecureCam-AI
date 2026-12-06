$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Proje .venv ortami bulunamadi.'
}
Push-Location -LiteralPath $root
try {
    & $python -m scripts.web_runner --stop
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $code
