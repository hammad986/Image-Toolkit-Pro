$ErrorActionPreference = "Stop"

Write-Host "Building Image Toolkit Pro EXE..."
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
pyinstaller --clean --noconfirm ImageToolkitPro.spec

Write-Host ""
Write-Host "Build complete."
Write-Host "EXE: dist\ImageToolkitPro.exe"
