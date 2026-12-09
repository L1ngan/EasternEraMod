"""
Compose 3x2 6-view inspection sheets (q34 / side / back / heel / legs / walk) and an overview grid.
Usage:
  python compose_sheets.py --renders-dir <dir> --params <params.json> --out-dir <out_dir> [--names k1,k2] [--title "..."]
"""
import argparse
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = (
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def load_font(size):
    for fp in FONT_CANDIDATES:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                continue
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(description="Compose 6-view inspection sheets and multi-shoe overview")
    ap.add_argument("--renders-dir", required=True, help="Directory containing <name>_final_<view>.png")
    ap.add_argument("--params", required=True, help="Path to params.json")
    ap.add_argument("--out-dir", required=True, help="Output directory for sheets and overview")
    ap.add_argument("--names", default=None, help="Comma-separated entry keys (default: all non-_ keys in params.json)")
    ap.add_argument("--title", default="高跟鞋 Mod 适配效果总览", help="Overview banner title")
    args = ap.parse_args()

    with open(args.params, "r", encoding="utf-8") as f:
        params = json.load(f)

    if args.names:
        keys = [k.strip() for k in args.names.split(",") if k.strip()]
    else:
        keys = [k for k in params.keys() if not k.startswith("_")]

    if not keys:
        raise RuntimeError(f"No shoe entries selected from {args.params}")

    f_big = load_font(34)
    f_mid = load_font(24)
    f_small = load_font(20)
    os.makedirs(args.out_dir, exist_ok=True)

    views = [
        ("q34", "前侧"),
        ("side", "侧面"),
        ("back", "背面"),
        ("heel", "后跟特写"),
        ("legs", "腰下"),
        ("walk", "行走屈伸"),
    ]

    tiles = []
    for key in keys:
        p = params[key]
        label_name = str(p.get("display_name", key))
        h_cm = float(p.get("H_cm", p.get("H", 0.0) * 100.0))
        tile_sz = 420
        sheet = Image.new("RGB", (tile_sz * 3, 110 + tile_sz * 2), (28, 30, 34))
        d = ImageDraw.Draw(sheet)
        d.text((20, 14), f"{label_name} · 穿在参考女体上", font=f_big, fill=(235, 235, 235))
        d.text(
            (20, 62),
            "RootOffset %.2f cm   FootRotation %s°   BallRotation %s°   缩放 %.2f (长度 ×%.2f)"
            % (h_cm, p["F"], p["B"], float(p.get("s", 1.0)), float(p.get("sy", 1.0))),
            font=f_mid,
            fill=(200, 205, 215),
        )
        for i, (v, vlabel) in enumerate(views):
            fn = os.path.join(args.renders_dir, f"{key}_final_{v}.png")
            if not os.path.exists(fn):
                continue
            im = Image.open(fn).convert("RGB").resize((tile_sz, tile_sz), Image.LANCZOS)
            x, y = (i % 3) * tile_sz, 110 + (i // 3) * tile_sz
            sheet.paste(im, (x, y))
            d.rectangle([x, y, x + 120, y + 34], fill=(0, 0, 0))
            d.text((x + 8, y + 4), vlabel, font=f_small, fill=(255, 255, 255))
        sheet_out = os.path.join(args.out_dir, f"sheet_{key}.png")
        sheet.save(sheet_out, quality=92)
        q34_path = os.path.join(args.renders_dir, f"{key}_final_q34.png")
        if os.path.exists(q34_path):
            q = Image.open(q34_path).convert("RGB").resize((600, 600), Image.LANCZOS)
            tiles.append((label_name, q))

    if tiles:
        cols = 2 if len(tiles) > 1 else 1
        rows = math.ceil(len(tiles) / cols)
        ov = Image.new("RGB", (600 * cols, 60 + 600 * rows), (28, 30, 34))
        d = ImageDraw.Draw(ov)
        d.text((20, 12), args.title, font=f_mid, fill=(235, 235, 235))
        for i, (label_name, q) in enumerate(tiles):
            x, y = (i % cols) * 600, 60 + (i // cols) * 600
            ov.paste(q, (x, y))
            d.rectangle([x, y, x + 220, y + 36], fill=(0, 0, 0))
            d.text((x + 8, y + 4), label_name, font=f_mid, fill=(255, 255, 255))
        ov.save(os.path.join(args.out_dir, "overview.png"), quality=92)
    print(f"composed {len(keys)} sheet(s) into {args.out_dir}")


if __name__ == "__main__":
    main()
