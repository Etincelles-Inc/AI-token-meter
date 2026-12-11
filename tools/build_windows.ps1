$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path -LiteralPath ".build-venv/Scripts/python.exe")) {
    python -m venv .build-venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create build environment" }
}
& ".build-venv/Scripts/python.exe" -m pip install -r tools/build-requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Build dependencies failed" }
& ".build-venv/Scripts/python.exe" -m compileall -q token_speedometer
if ($LASTEXITCODE -ne 0) { throw "Source compilation failed" }
& ".build-venv/Scripts/python.exe" -m unittest discover -s tests -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
& ".build-venv/Scripts/python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name EtincellesTokenMeter --icon token_speedometer/assets/etincelles.ico --manifest tools/windows-application.xml --add-data "token_speedometer/assets:token_speedometer/assets" --exclude-module gi --exclude-module cairo --exclude-module token_speedometer.gtk_gui launcher.py
if ($LASTEXITCODE -ne 0) { throw "Executable build failed" }
& ".build-venv/Scripts/python.exe" tools/collect_notices.py
if ($LASTEXITCODE -ne 0) { throw "Runtime license collection failed" }
Write-Output "Built dist/EtincellesTokenMeter.exe"
