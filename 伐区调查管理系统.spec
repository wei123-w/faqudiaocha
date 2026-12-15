# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['D:\\Visual\\项目\\小鱼伐区调查计算系统\\src\\main.py'],
    pathex=[],
    binaries=[],
    datas=[('D:\\Visual\\项目\\小鱼伐区调查计算系统\\src\\templates', 'src/templates'), ('D:\\Visual\\项目\\小鱼伐区调查计算系统\\src\\assets', 'src/assets'), ('D:\\Visual\\项目\\小鱼伐区调查计算系统\\assets', 'assets')],
    hiddenimports=['PyQt6', 'pandas', 'reportlab', 'openpyxl', 'xlsxwriter'],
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
    a.binaries,
    a.datas,
    [],
    name='伐区调查管理系统',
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
    icon=['D:\\Visual\\项目\\小鱼伐区调查计算系统\\assets\\app-icon.ico'],
)
