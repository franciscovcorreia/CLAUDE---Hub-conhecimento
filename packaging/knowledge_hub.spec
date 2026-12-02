# -*- mode: python ; coding: utf-8 -*-
# Construção:  pyinstaller packaging/knowledge_hub.spec --noconfirm
import os
from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
SRC = os.path.join(ROOT, "src")

hidden = collect_submodules("knowledge_hub") + ["snowballstemmer", "striprtf.striprtf", "olefile", "xlrd", "lxml.etree"]

a = Analysis(
    [os.path.join(SRC, "knowledge_hub", "__main__.py")],
    pathex=[SRC],
    datas=[(os.path.join(SRC, "knowledge_hub", "resources", "*.json"), "knowledge_hub/resources")],
    hiddenimports=hidden,
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtNetwork",
              "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtQuick", "PySide6.QtQml", "matplotlib",
              "pymupdf4llm", "pymupdf_layout"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="KnowledgeHub", console=False,
          icon=None, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="KnowledgeHub")
