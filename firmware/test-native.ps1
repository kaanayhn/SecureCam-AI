[CmdletBinding()]
param(
    [switch]$BuildOnly,
    [string]$BuildDirectory
)

$ErrorActionPreference = 'Stop'
if (-not $BuildDirectory) {
    $BuildDirectory = Join-Path $PSScriptRoot '.pio\build\native'
}
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue) -or $env:VSCMD_ARG_TGT_ARCH -ne 'x64') {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere)) { throw 'Visual Studio C++ x64 tools were not found.' }
    $visualStudio = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ($LASTEXITCODE -ne 0 -or -not $visualStudio) { throw 'Visual Studio C++ x64 tools were not found.' }
    Import-Module (Join-Path $visualStudio 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
    Enter-VsDevShell -VsInstallPath $visualStudio -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64'
}

$build = (New-Item -ItemType Directory -Path $BuildDirectory -Force).FullName
$include = Join-Path $PSScriptRoot 'include'
$cameraSdk = Join-Path $PSScriptRoot 'test\camera_sdk'
$cameraAdapter = Join-Path $PSScriptRoot 'src\esp32\production\ov3660_camera.cpp'
$buzzerAdapter = Join-Path $PSScriptRoot 'src\esp32\pwm_buzzer.cpp'
$jsonInclude = Join-Path $PSScriptRoot '.pio\libdeps\native\nlohmann-json\single_include'
if (-not (Test-Path -LiteralPath (Join-Path $jsonInclude 'nlohmann\json.hpp'))) {
    throw 'Install the pinned native dependency first with: pio pkg install -d firmware -e native'
}
$core = Join-Path $PSScriptRoot 'src\core'
$integration = Join-Path $PSScriptRoot 'src\integration'
$tests = Join-Path $PSScriptRoot 'test\test_core'
$sources = @(Get-ChildItem -LiteralPath $core, $integration, $tests -Filter '*.cpp' -Recurse -File |
    Sort-Object FullName | ForEach-Object FullName)
Push-Location -LiteralPath $build
try {
    & cl.exe /std:c++17 /EHsc /W4 /WX /utf-8 "/I$include" "/I$cameraSdk" "/external:I$jsonInclude" /external:W0 @sources $cameraAdapter $buzzerAdapter /Fe:program.exe
    $result = $LASTEXITCODE
    if ($result -eq 0 -and -not $BuildOnly) {
        & .\program.exe
        $result = $LASTEXITCODE
    }
} finally {
    Pop-Location
}
exit $result
