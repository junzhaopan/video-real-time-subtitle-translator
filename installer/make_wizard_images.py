"""生成 Inno Setup 安装向导的左侧竖图 (164x314) 与右上小图 (55x58)。"""
from __future__ import annotations

import pathlib

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(__file__).resolve().parent
LOGO = ROOT / "assets" / "app.png"

ACCENT = (109, 139, 255)
ACCENT2 = (139, 92, 246)
TEXT = (237, 243, 255)
TEXT2 = (154, 169, 196)
MUTED = (100, 115, 143)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for name in (("msyhbd.ttc" if bold else "msyh.ttc"), "msyh.ttc", "simhei.ttf"):
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)
        except OSError:
            continue
    return ImageFont.load_default()


def vertical_gradient(w: int, h: int, top: tuple, bottom: tuple) -> Image.Image:
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            px[x, y] = c
    return img


def add_glow(img: Image.Image, cx: int, cy: int, radius: int, color: tuple, strength: int) -> None:
    w, h = img.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color + (strength,))
    layer = layer.filter(ImageFilter.GaussianBlur(radius * 0.55))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))


def make_big() -> None:
    W, H = 164, 314
    img = vertical_gradient(W, H, (26, 36, 64), (9, 14, 25))
    add_glow(img, 82, -10, 110, ACCENT, 120)
    add_glow(img, 150, 250, 90, ACCENT2, 70)
    add_glow(img, 30, 150, 70, ACCENT, 40)

    # 顶部线条点缀
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 2), fill=(109, 139, 255))

    # Logo
    logo = Image.open(LOGO).convert("RGBA")
    ls = 92
    logo = logo.resize((ls, ls), Image.LANCZOS)
    img.paste(logo, ((W - ls) // 2, 52), logo)

    d = ImageDraw.Draw(img)
    def center_text(y: int, text: str, f, fill, spacing: int = 0) -> None:
        if spacing:
            # 手动字距
            widths = [d.textlength(ch, font=f) for ch in text]
            total = sum(widths) + spacing * (len(text) - 1)
            x = (W - total) / 2
            for ch, w in zip(text, widths):
                d.text((x, y), ch, font=f, fill=fill)
                x += w + spacing
            return
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=fill)

    center_text(154, "字幕同传", font(24, bold=True), TEXT)
    center_text(192, "实时视频字幕翻译", font(12), TEXT2)
    d.line((44, 218, 120, 218), fill=(51, 72, 110), width=1)
    center_text(232, "本机 OCR 识别", font(10), MUTED)
    center_text(247, "离线模型翻译", font(10), MUTED)
    center_text(288, "v1.0.0", font(9), (70, 86, 116))

    img.save(OUT / "wizard.bmp", "BMP")


def make_small() -> None:
    W, H = 55, 58
    img = Image.new("RGB", (W, H), (21, 29, 46))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W - 1, H - 1), outline=(51, 72, 110))
    logo = Image.open(LOGO).convert("RGBA").resize((40, 40), Image.LANCZOS)
    img.paste(logo, ((W - 40) // 2, (H - 40) // 2), logo)
    img.save(OUT / "wizard_small.bmp", "BMP")


if __name__ == "__main__":
    make_big()
    make_small()
    print("wizard images saved to", OUT)
