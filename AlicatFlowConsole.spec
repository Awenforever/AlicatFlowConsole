# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path as _Path

from PyInstaller.utils.hooks import collect_submodules

hiddenimports = []
hiddenimports += collect_submodules('alicat_console')

# What goes into the bundle: only the faces the UI actually asks for.  The
# Invictus family ships six weights at ~11 MB each; Thin/Ultralight/Light were
# never referenced and cost 33 MB in every download.
_KEEP_FONTS = {
    "Inter-Regular.ttf",
    "Inter-Medium.ttf",
    "Inter-SemiBold.ttf",
    "InvictusSansSC-Regular.ttf",
    "InvictusSansSC-Semibold.ttf",
}

_assets = _Path("assets")
datas = []
for _item in sorted(_assets.iterdir()):
    if _item.is_dir():
        if _item.name == "fonts":
            for _font in sorted(_item.glob("*.ttf")):
                if _font.name in _KEEP_FONTS:
                    datas.append((str(_font), "assets/fonts"))
        else:
            datas.append((str(_item), "assets/" + _item.name))
    else:
        datas.append((str(_item), "assets"))
datas.append(("alicat_console/data", "alicat_console/data"))

# What stays out: PIL rides in through openpyxl's optional image support and
# numpy comes with it; neither is reachable from this app (source scan), and
# together they cost ~38 MB.
excludes = ["PIL", "numpy", "scipy", "matplotlib", "pandas", "tkinter", "pytest"]

a = Analysis(
    ['run_app.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AlicatFlowConsole',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets\\alicat.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AlicatFlowConsole',
)
