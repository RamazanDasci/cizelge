$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    throw "Sanal ortam bulunamadı. Önce README içindeki geliştirme kurulumunu tamamlayın."
}

Push-Location $ProjectRoot
try {
    & $VenvPython -m unittest discover -s tests -v
    & $VenvPython -m PyInstaller --noconfirm --clean Timetable.spec
    Write-Host "EXE hazır: $ProjectRoot\dist\Timetable\Timetable.exe"
}
finally {
    Pop-Location
}
