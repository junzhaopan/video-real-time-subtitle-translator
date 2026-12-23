# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：字幕同传（onedir，无控制台窗口）。

用法：
    .venv\\Scripts\\pyinstaller.exe --noconfirm --clean subtitle_translate.spec

产物：dist/字幕同传/字幕同传.exe
models/ 与 data/ 目录不放进 _internal，而是与 exe 同级（见 core/config.py 的 app_root）。
"""
from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)

datas = []
# RapidOCR 的 config.yaml、models/*.onnx 与字典（运行时按 __file__ 定位）
datas += collect_data_files("rapidocr_onnxruntime")
datas += collect_data_files("sentencepiece")

binaries = []
# ctranslate2 在 __init__.py 里用 os.add_dll_directory + glob 加载自身目录下的 dll
binaries += collect_dynamic_libs("ctranslate2")

hiddenimports = []
hiddenimports += collect_submodules("rapidocr_onnxruntime")
hiddenimports += ["ctranslate2", "sentencepiece"]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "unittest",
        "pydoc",
        "doctest",
        "lib2to3",
        "test",
        "matplotlib",
        "scipy",
        "pandas",
        "torch",
        "transformers",
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="字幕同传",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/app.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="字幕同传",
)
