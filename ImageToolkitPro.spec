# PyInstaller spec for building Image Toolkit Pro on Windows.

from pathlib import Path

block_cipher = None
project_root = Path.cwd()

a = Analysis(
    ["main.py"],
    pathex=[str(project_root)],
    binaries=[],
    datas=[
        ("assets", "assets"),
        ("VERSION", "."),
        ("LICENSE", "."),
        ("CHANGELOG.md", "."),
    ],
    hiddenimports=[
        "cv2",
        "PIL",
        "PIL.Image",
        "PIL.ImageTk",
        "numpy",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="ImageToolkitPro",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/icons/image_toolkit_pro.ico",
)
