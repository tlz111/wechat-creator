#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a 1080x608 WeChat-style cover from one or two images and overlay text.

Examples:
    python make_cover.py --out assets/cover.jpg
    python make_cover.py --left a.jpg --right b.jpg \
        --kicker "kgty 的公开日记" --date 2026.12.20 \
        --left-label OpenAI --right-label 数学界 \
        --left-word 宣称 --right-word 待验证 \
        --bottom "OpenAI × BSD 秩猜想" --out assets/cover.jpg
"""

from __future__ import annotations

import argparse
import datetime as _dt
import os
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont
except Exception as error:  # pragma: no cover
    print("make_cover.py requires Pillow.", file=sys.stderr)
    print(f"Import error: {error}", file=sys.stderr)
    raise SystemExit(2)

DESIGN_W, DESIGN_H = 1080, 608


def find_font(bold: bool, explicit: str | None = None) -> str | None:
    if explicit:
        return explicit if Path(explicit).is_file() else None
    env_name = "WECHAT_CREATOR_FONT_BOLD" if bold else "WECHAT_CREATOR_FONT_REGULAR"
    if os.environ.get(env_name):
        return os.environ[env_name]
    if bold:
        candidates = [
            "C:/Windows/Fonts/msyhbd.ttc",
            "C:/Windows/Fonts/msyh.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    else:
        candidates = [
            "C:/Windows/Fonts/msyh.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    return None


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def fit_font(draw: ImageDraw.ImageDraw, text: str, font_path: str, max_width: int, start_size: int, minimum: int = 14) -> ImageFont.FreeTypeFont:
    size = start_size
    while size > minimum:
        candidate = font(font_path, size)
        if draw.textlength(text, font=candidate) <= max_width:
            return candidate
        size -= 2
    return font(font_path, minimum)


def cover_crop(image: Image.Image, width: int, height: int) -> Image.Image:
    image = image.convert("RGB")
    scale = max(width / image.width, height / image.height)
    resized = image.resize(
        (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
        Image.LANCZOS,
    )
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def gradient(width: int, height: int, start: tuple[int, int, int], end: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGB", (width, height), start)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(round(start[i] + (end[i] - start[i]) * t) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)
    return image


def parse_hex(value: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        return fallback
    try:
        return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return fallback


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a branded 1080x608 WeChat cover.")
    parser.add_argument("--out", required=True, help="Output JPEG path")
    parser.add_argument("--left", help="Left background image")
    parser.add_argument("--right", help="Right background image")
    parser.add_argument("--kicker", default="kgty 的公开日记", help="Small tag at top left")
    parser.add_argument("--date", default=_dt.date.today().strftime("%Y.%m.%d"), help="Date at top right")
    parser.add_argument("--left-label", default="", help="Small label above the left word")
    parser.add_argument("--right-label", default="", help="Small label above the right word")
    parser.add_argument("--left-word", default="", help="Large word on the left")
    parser.add_argument("--right-word", default="", help="Large word on the right")
    parser.add_argument("--bottom", default="", help="Bottom center line")
    parser.add_argument("--width", type=int, default=DESIGN_W, help="Output width")
    parser.add_argument("--height", type=int, default=DESIGN_H, help="Output height")
    parser.add_argument("--background", default="#0B1020", help="Fallback background color")
    parser.add_argument("--font-bold", help="Bold font path (default: auto-detect)")
    parser.add_argument("--font-regular", help="Regular font path (default: auto-detect)")
    args = parser.parse_args()

    width, height = DESIGN_W, DESIGN_H
    font_bold = find_font(True, args.font_bold)
    font_regular = find_font(False, args.font_regular)
    if font_bold is None:
        font_bold = font_regular
    if font_regular is None:
        font_regular = font_bold
    if font_bold is None or font_regular is None:
        print("No usable font found. Pass --font-bold and --font-regular, or set WECHAT_CREATOR_FONT_BOLD/REGULAR.", file=sys.stderr)
        return 2

    base_color = parse_hex(args.background, (11, 16, 32))
    left_path = Path(args.left) if args.left else None
    right_path = Path(args.right) if args.right else None
    if left_path and not left_path.is_file():
        print(f"Left image not found: {left_path}", file=sys.stderr)
        return 2
    if right_path and not right_path.is_file():
        print(f"Right image not found: {right_path}", file=sys.stderr)
        return 2

    if left_path and right_path:
        left = cover_crop(Image.open(left_path), width // 2, height)
        right = cover_crop(Image.open(right_path), width - width // 2, height)
        cover = Image.new("RGB", (width, height))
        cover.paste(ImageEnhance.Brightness(left).enhance(0.82), (0, 0))
        cover.paste(ImageEnhance.Brightness(right).enhance(0.82), (width // 2, 0))
    elif left_path or right_path:
        source = left_path or right_path
        cover = ImageEnhance.Brightness(cover_crop(Image.open(source), width, height)).enhance(0.82)
    else:
        cover = gradient(width, height, base_color, (19, 27, 54))

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for y in range(height):
        t = y / height
        alpha = int(30 + 140 * max(0.0, (t - 0.2) / 0.8))
        draw.line([(0, y), (width, y)], fill=(4, 8, 20, alpha))
    for x in range(width):
        edge = min(x, width - x) / 140.0
        if edge < 1:
            draw.line([(x, 0), (x, height)], fill=(4, 8, 20, int((1 - edge) * 80)))

    white = (255, 255, 255, 255)
    orange = (255, 170, 70, 255)
    cyan = (130, 235, 255, 255)

    if args.kicker:
        kicker_font = fit_font(draw, args.kicker, font_bold, 600, 27)
        tag_width = draw.textlength(args.kicker, font=kicker_font)
        draw.rounded_rectangle([46, 38, 46 + tag_width + 44, 92], radius=27, fill=(8, 12, 26, 190))
        draw.text((68, 47), args.kicker, font=kicker_font, fill=orange)
    if args.date:
        date_font = fit_font(draw, args.date, font_regular, 300, 24)
        date_width = draw.textlength(args.date, font=date_font)
        draw.text((width - 60 - date_width, 50), args.date, font=date_font, fill=(235, 240, 250, 220))

    left_x, right_x, label_y, word_y = 60, width // 2 + 48, 268 - 42, 268
    if args.left_word:
        word_font = fit_font(draw, args.left_word, font_bold, width // 2 - 80, 104)
        if args.left_label:
            label_font = fit_font(draw, args.left_label, font_bold, width // 2 - 80, 30)
            draw.text((left_x + 3, label_y + 3), args.left_label, font=label_font, fill=(0, 0, 0, 190))
            draw.text((left_x, label_y), args.left_label, font=label_font, fill=(255, 228, 190, 255))
        draw.text((left_x + 4, word_y + 6), args.left_word, font=word_font, fill=(0, 0, 0, 160))
        draw.text((left_x, word_y), args.left_word, font=word_font, fill=white)
    if args.right_word:
        word_font = fit_font(draw, args.right_word, font_bold, width // 2 - 80, 104)
        if args.right_label:
            label_font = fit_font(draw, args.right_label, font_bold, width // 2 - 80, 30)
            draw.text((right_x + 3, label_y + 3), args.right_label, font=label_font, fill=(0, 0, 0, 190))
            draw.text((right_x, label_y), args.right_label, font=label_font, fill=(200, 247, 255, 255))
        draw.text((right_x + 4, word_y + 6), args.right_word, font=word_font, fill=(0, 0, 0, 160))
        draw.text((right_x, word_y), args.right_word, font=word_font, fill=cyan)

    if args.bottom:
        bottom_font = fit_font(draw, args.bottom, font_regular, 960, 27)
        bottom_width = draw.textlength(args.bottom, font=bottom_font)
        draw.text(((width - bottom_width) / 2, height - 62), args.bottom, font=bottom_font, fill=(255, 255, 255, 225))
    if args.left_word and args.right_word:
        draw.line([(width // 2, 200), (width // 2, 430)], fill=(255, 255, 255, 80), width=2)

    cover = Image.alpha_composite(cover.convert("RGBA"), overlay).convert("RGB")
    if args.width != DESIGN_W or args.height != DESIGN_H:
        cover = cover.resize((args.width, args.height), Image.LANCZOS)
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    cover.save(output, "JPEG", quality=92)
    print(f"saved: {output} ({cover.width}x{cover.height})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
