#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 cc_switch/assets/icon.png 与 icon.ico。

依赖 Pillow（仅在生成图标时需要，运行程序不需要）::

    python scripts/generate_icon.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 512
TOP = (59, 130, 246)      # #3b82f6
BOTTOM = (30, 58, 138)    # #1e3a8a
WHITE = (255, 255, 255, 255)


def _gradient(size):
    image = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(image)
    for y in range(size):
        t = y / max(1, size - 1)
        color = tuple(int(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3))
        draw.line([(0, y), (size, y)], fill=color)
    return image


def build(size=SIZE):
    base = _gradient(size)

    mask = Image.new("L", (size, size), 0)
    mdraw = ImageDraw.Draw(mask)
    radius = int(size * 0.22)
    mdraw.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    icon.paste(base, (0, 0), mask)

    draw = ImageDraw.Draw(icon)
    s = size / 256.0

    def sc(points):
        return [(x * s, y * s) for x, y in points]

    # 上方箭头：向右
    draw.polygon(sc([(58, 96), (146, 96), (146, 72), (194, 104),
                     (146, 136), (146, 112), (58, 112)]), fill=WHITE)
    # 下方箭头：向左
    draw.polygon(sc([(198, 160), (110, 160), (110, 184), (62, 152),
                     (110, 120), (110, 144), (198, 144)]), fill=WHITE)
    return icon


def main():
    root = Path(__file__).resolve().parent.parent
    assets = root / "cc_switch" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    icon = build()
    png = assets / "icon.png"
    icon.save(png)
    icon.save(assets / "icon.ico",
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                     (128, 128), (256, 256)])
    print("已生成:", png)
    print("已生成:", assets / "icon.ico")


if __name__ == "__main__":
    main()