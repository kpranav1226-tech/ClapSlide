$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    throw "Virtual environment not found at $Py. Run uv venv and install dependencies first."
}

Write-Host "[1/4] Generating high-resolution icon assets..." -ForegroundColor Cyan
$env:PYTHONPATH = Join-Path $Root "src"
& $Py -m clapslide.generate_icon
if ($LASTEXITCODE -ne 0) { throw "Icon generation failed." }

Write-Host "[2/4] Running automated unit tests..." -ForegroundColor Cyan
& $Py -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Unit tests failed." }

Write-Host "[3/4] Building standalone ClapSlide.exe with PyInstaller..." -ForegroundColor Cyan
if (Test-Path "$Root\build") { Remove-Item "$Root\build" -Recurse -Force }
if (Test-Path "$Root\dist\ClapSlide") { Remove-Item "$Root\dist\ClapSlide" -Recurse -Force }
& $Py -m PyInstaller --clean --noconfirm "$Root\ClapSlide.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

Write-Host "[4/4] Building Windows installer ClapSlide_Setup.exe..." -ForegroundColor Cyan
$IsccCandidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($cmd) { $Iscc = $cmd.Source }
}

if ($Iscc) {
    New-Item -ItemType Directory -Force -Path "$Root\dist\installer" | Out-Null
    & $Iscc "$Root\installer\ClapSlide.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }
    Write-Host "Installer created: $Root\dist\installer\ClapSlide_Setup.exe" -ForegroundColor Green
} else {
    Write-Host "Inno Setup (ISCC.exe) not found. Standalone app built at: $Root\dist\ClapSlide\ClapSlide.exe" -ForegroundColor Yellow
}
