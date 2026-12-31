# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [
    ("assets", "assets"),
    ("dropdown_options.json", "."),
    ("update_config.json", "."),
]
binaries = []
hiddenimports = [
    "reportlab.graphics.barcode.code128",
    "reportlab.graphics.barcode.usps",
    "reportlab.graphics.barcode.usps4s",
    "reportlab.graphics.barcode.code39",
    "reportlab.graphics.barcode.code93",
]
for package in ("numpy", "reportlab", "PIL", "pandas", "openpyxl", "xlrd"):
    tmp = collect_all(package)
    datas += tmp[0]; binaries += tmp[1]; hiddenimports += tmp[2]
hiddenimports += collect_submodules("reportlab.graphics.barcode")
hiddenimports += ["PIL.Image", "reportlab.pdfbase.pdfmetrics",
                  "reportlab.lib.fonts", "encodings.idna"]

a = Analysis(
    ["main.py"], pathex=[], binaries=binaries, datas=datas,
    hiddenimports=hiddenimports, hookspath=[], hooksconfig={},
    runtime_hooks=[], excludes=[], noarchive=False, optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True,
    name="ValoraMas_Preciadores", debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, disable_windowed_traceback=False,
    icon="assets/icon.ico",
    argv_emulation=False, target_arch=None,
    codesign_identity=None, entitlements_file=None,
)
coll = COLLECT(
    exe, a.binaries, a.datas, strip=False, upx=False,
    upx_exclude=[], name="ValoraMas_Preciadores",
)
