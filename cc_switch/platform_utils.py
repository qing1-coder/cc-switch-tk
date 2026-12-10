# -*- coding: utf-8 -*-
"""平台差异的小工具：打开文件/目录、用户界面语言等。"""

import os
import subprocess
import sys
from pathlib import Path


def open_path(path) -> None:
    """用系统默认程序打开文件或目录。"""
    path = str(path)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def assets_dir() -> Path:
    return Path(__file__).resolve().parent / "assets"


def app_icon_png() -> Path:
    return assets_dir() / "icon.png"


def app_icon_ico() -> Path:
    return assets_dir() / "icon.ico"