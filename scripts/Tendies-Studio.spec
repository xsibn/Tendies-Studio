# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.hooks import copy_metadata

root = Path(SPECPATH).resolve().parent
datas = [(str(root / name), destination) for name, destination in [
    ('assets/models', 'assets/models'),
    ('assets/template.tendies', 'assets'),
    ('assets/icon.png', 'assets'),
    ('docs/QUICKSTART_EN.md', 'docs'),
    ('docs/QUICKSTART_RU.md', 'docs'),
    ('docs/THIRD_PARTY_NOTICES.md', 'docs'),
]]
binaries = []
hiddenimports = []
datas += copy_metadata('imageio-ffmpeg')
tmp_ret = collect_all('onnxruntime')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('imageio_ffmpeg')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    [str(root / 'app/studio.py')],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Tendies-Studio',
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
    version=str(root / 'scripts/version_info.txt'),
    icon=[str(root / 'assets/icon.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Tendies-Studio',
)
