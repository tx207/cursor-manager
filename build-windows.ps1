<#
.SYNOPSIS
    Build Cursor Shuffle for Windows (portable ZIP and/or NSIS installer).
.DESCRIPTION
    Run from the repository root on Windows. Python 3.10+, PyInstaller and
    Pillow are required. NSIS is required unless -SkipNSIS is specified.
#>

param(
    [string]$Version = "1.1.0",
    [ValidateSet("x64")][string]$Arch = "x64",
    [switch]$SkipPyInstaller,
    [switch]$SkipNSIS,
    [switch]$SkipPortable
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($SkipNSIS -and $SkipPortable) {
    throw "Nothing to package: enable at least one of portable ZIP or NSIS."
}
if ($Version -notmatch '^\d+\.\d+\.\d+(\.\d+)?$') {
    throw "Version must be numeric, for example 1.1.0 or 1.1.0.0 (without a leading v)."
}

$ROOT = $PSScriptRoot
Set-Location $ROOT
$DIST_DIR = "$ROOT\dist\cursor-shuffle"
$APPDIR = "$ROOT\AppDir"
$OUTPUT_DIR = "$ROOT\dist"
$INSTALLER_NAME = "Cursor_Shuffle_Setup_${Version}_${Arch}.exe"
$PORTABLE_NAME = "Cursor_Shuffle_Portable_${Version}_${Arch}.zip"
$PORTABLE_DIR = "$OUTPUT_DIR\Cursor_Shuffle_Portable_${Version}_${Arch}"
$VENV_PYTHON = "$ROOT\.venv\Scripts\python.exe"
$VI_VERSION = if ($Version.Split('.').Count -eq 3) { "${Version}.0" } else { $Version }

Write-Host "==> Cursor Shuffle Windows Build" -ForegroundColor Cyan
Write-Host "    Version: $Version ($VI_VERSION)  Arch: $Arch"

if (-not (Test-Path $VENV_PYTHON)) {
    throw "Missing $VENV_PYTHON. Create it with: python -m venv .venv"
}

Write-Host "`n==> Generating Windows ICO from SVG..." -ForegroundColor Yellow
& $VENV_PYTHON "$ROOT\scripts\generate-windows-icon.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$ICON_PATH = "$ROOT\data\icons\hicolor\scalable\apps\io.github.tx207.cursor-shuffle.ico"
if (-not (Test-Path $ICON_PATH)) { throw "Icon generation did not create $ICON_PATH" }

if (-not $SkipPyInstaller) {
    & $VENV_PYTHON -c "import PyInstaller" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller is missing. Install with: .venv\Scripts\pip.exe install pyinstaller pillow"
    }

    Write-Host "`n==> Running PyInstaller..." -ForegroundColor Yellow
    Remove-Item -Recurse -Force "$ROOT\dist", "$ROOT\build", $APPDIR -ErrorAction SilentlyContinue
    & $VENV_PYTHON -m PyInstaller --noconfirm --clean "$ROOT\cursor-shuffle-win.spec"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

if (-not (Test-Path "$DIST_DIR\cursor-shuffle.exe")) {
    throw "PyInstaller output not found: $DIST_DIR\cursor-shuffle.exe"
}

# Portable ZIP is independent of NSIS.
if (-not $SkipPortable) {
    Write-Host "`n==> Creating portable ZIP..." -ForegroundColor Yellow
    Remove-Item -Recurse -Force $PORTABLE_DIR -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Path $PORTABLE_DIR | Out-Null
    Copy-Item -Recurse -Force "$DIST_DIR\*" "$PORTABLE_DIR\"
    Compress-Archive -Path "$PORTABLE_DIR\*" -DestinationPath "$OUTPUT_DIR\$PORTABLE_NAME" -Force
    if (-not (Test-Path "$OUTPUT_DIR\$PORTABLE_NAME")) { throw "Portable ZIP was not created" }
    Write-Host "==> Portable ZIP created: $PORTABLE_NAME" -ForegroundColor Green
}

if (-not $SkipNSIS) {
    Write-Host "`n==> Building NSIS installer..." -ForegroundColor Yellow
    $MAKENSIS = "makensis"
    if (-not (Get-Command $MAKENSIS -ErrorAction SilentlyContinue)) {
        $NSIS_PATHS = @(
            "C:\Program Files (x86)\NSIS\makensis.exe",
            "C:\Program Files\NSIS\makensis.exe",
            "$env:ProgramFiles\NSIS\makensis.exe",
            "${env:ProgramFiles(x86)}\NSIS\makensis.exe"
        )
        foreach ($path in $NSIS_PATHS) {
            if (Test-Path $path) { $MAKENSIS = $path; break }
        }
    }
    if (-not (Get-Command $MAKENSIS -ErrorAction SilentlyContinue)) {
        throw "NSIS/makensis was not found. Install NSIS or rerun with -SkipNSIS to build only the portable ZIP."
    }

    $NSIS_SCRIPT = "$ROOT\installer.nsi"
    if (-not (Test-Path $NSIS_SCRIPT)) { throw "NSIS script not found: $NSIS_SCRIPT" }
    $PACKAGE_SOURCE = if ($SkipPortable) { $DIST_DIR } else { $PORTABLE_DIR }
    $NSIS_DEFINES = @(
        "/DVERSION=$Version",
        "/DARCH=$Arch",
        "/DVI_VERSION=$VI_VERSION",
        "/DOUTPUT=$OUTPUT_DIR\$INSTALLER_NAME",
        "/DSOURCEDIR=$PACKAGE_SOURCE"
    )
    Remove-Item -Force "$OUTPUT_DIR\$INSTALLER_NAME" -ErrorAction SilentlyContinue
    & $MAKENSIS $NSIS_DEFINES $NSIS_SCRIPT
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if (-not (Test-Path "$OUTPUT_DIR\$INSTALLER_NAME")) { throw "NSIS completed without creating $INSTALLER_NAME" }
    Write-Host "==> NSIS installer created: $INSTALLER_NAME" -ForegroundColor Green
}

Write-Host "`n==> Build completed successfully!" -ForegroundColor Cyan
Write-Host "Output directory: $OUTPUT_DIR"
if (-not $SkipNSIS) { Write-Host "  - $INSTALLER_NAME (NSIS installer)" }
if (-not $SkipPortable) { Write-Host "  - $PORTABLE_NAME (portable ZIP)" }
