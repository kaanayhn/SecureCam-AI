param(
    [switch]$Demo,
    [switch]$Webcam,
    [switch]$RealTelegram,
    [switch]$OpenBrowser
)

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Proje .venv ortami bulunamadi. README kurulum adimlarini uygulayin.'
}
$runnerArgs = @('-m', 'scripts.web_runner')
if ($Demo) { $runnerArgs += '--demo' }
if ($Webcam) { $runnerArgs += '--webcam' }
if ($RealTelegram) { $runnerArgs += '--real-telegram' }
if ($OpenBrowser) { $runnerArgs += '--open-browser' }
Push-Location -LiteralPath $root
try {
    & $python @runnerArgs
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $code
