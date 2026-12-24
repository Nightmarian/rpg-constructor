# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('assets', 'assets')]
binaries = []
hiddenimports = ['imageio.plugins.ffmpeg', 'imageio.plugins.pillow', 'vlc', 'cffi', '_cffi_backend', 'numpy']
for name in ('imageio_ffmpeg', 'pygame', 'miniaudio'):
    try:
        found = collect_all(name)
        datas += found[0]
        binaries += found[1]
        hiddenimports += found[2]
    except Exception:
        pass

a = Analysis(
    ['player_main.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['editor', 'recap', 'screen_recorder', 'keyboard', 'unittest', 'pydoc', 'doctest', 'test', 'tests'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='RPG-Player',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon/icon.ico'],
)
