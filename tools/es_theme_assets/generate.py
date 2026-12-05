#!/usr/bin/env python3
"""Regenerate the MakeCode Arcade artwork under assets/ from the source logos.

Inputs (source of truth):
  tools/experimental/firmware-pr/data/mca_icons/system.png      1000x287 RGBA, purple banner + white text + 6-colour stripe
  docs/static/logo.svg (pxt-arcade)                             official 4-colour square logo (colours hardcoded below)

Outputs: assets/es-theme-<theme>/...  (exactly matching what is deployed on r36s / k36 / rgb30c)

Dependencies:
  - Python 3 + Pillow
  - potrace (Windows-only path used here) to convert the white letters to SVG paths
    for the replica theme.  ES's SVG renderer does NOT support <image>; base64
    inlining or external PNG refs render a blank system view.
    If potrace is unavailable, leave assets/es-theme-replica/logos/makecode.svg
    untouched -- it is checked in and does not need regeneration.

Run from repository root:  python3 tools/es_theme_assets/generate.py
"""
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "tools/experimental/firmware-pr/data/mca_icons/system.png"
ASSETS = Path(__file__).resolve().parent / "assets"
TMP = Path(__file__).resolve().parent / ".gen_tmp"
POTRACE = Path("C:/Program Files (x86)/奎享雕刻/potrace-1.15.win64/potrace.exe")

logo = Image.open(SRC).convert("RGBA")

THEME_XML = """<theme>
<formatVersion>7</formatVersion>
<include>./../theme.xml</include>
<view name="basic, detailed, video, grid">
  <text name="nameLabel" extra="true"><text>MakeCode Arcade</text></text>
</view>
<view name="system">
  <text name="sys_line2" extra="true"><text>MakeCode Arcade</text></text>
  <text name="shortdescription" extra="true"><text>2018  ·  Microsoft</text></text>
  <text name="longdescription" extra="true">
    <text>MakeCode Arcade is a beginner-friendly game editor where you build pixel-art games with blocks or JavaScript.</text>
  </text>
</view>
</theme>
"""


def out(theme, rel):
    p = ASSETS / f"es-theme-{theme}" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def plain_logos():
    # nes-box / freeplay / simply-basic / minimal-arkos / sagabox all use the raw 1000x287 image
    for theme, rel in [
        ("nes-box", "makecode/system.png"),
        ("freeplay", "makecode/system.png"),
        ("simply-basic", "_art/logos/makecode.png"),
        ("minimal-arkos", "art/makecode.png"),
        ("sagabox", "_art/logos/makecode.png"),
    ]:
        shutil.copy(SRC, out(theme, rel))
    shutil.copy(ROOT / "tools/experimental/firmware-pr/data/mca_icons/background_icon.png",
                out("nes-box", "makecode/background_icon.png"))
    for theme in ("nes-box", "sagabox", "sagamodern", "saganx", "simply-basic", "switch"):
        out(theme, "makecode/theme.xml").write_text(THEME_XML, encoding="utf-8")


def sagabox_character():
    # 1080x1080 transparent, logo centred with soft shadow (characters/${system.theme}.png)
    W = H = 1080
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    maxw = int(W * 0.88)
    l = logo.resize((maxw, int(logo.height * maxw / logo.width)), Image.LANCZOS)
    shadow = Image.new("RGBA", l.size, (0, 0, 0, 0))
    shadow.putalpha(l.getchannel("A").filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.45)))
    canvas.alpha_composite(shadow, ((W - l.width)//2 + 8, (H - l.height)//2 + 20))
    canvas.alpha_composite(l, ((W - l.width)//2, (H - l.height)//2))
    canvas.save(out("sagabox", "_art/characters/makecode.png"))


def sagamodern():
    # Bright pixel-art backgrounds (NOT dark gradient -- that looks blank on the device).
    def bg(w, h, rel):
        im = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(im)
        for y in range(h):
            k = y / max(1, h - 1)
            d.line((0, y, w, y), fill=(int(135 - 25*k), int(190 - 40*k), int(235 - 10*k)))
        gy = int(h * 0.74)
        d.rectangle((0, gy, w, h), fill=(126, 62, 158))
        d.rectangle((0, gy, w, gy + 6), fill=(92, 44, 118))
        for cx, cy, s in [(w*0.16, h*0.18, 9), (w*0.72, h*0.12, 12), (w*0.45, h*0.28, 7)]:
            for dx in range(-2, 3):
                for dy in range(-1, 2):
                    d.rectangle((cx+dx*s, cy+dy*s, cx+dx*s+s-1, cy+dy*s+s-1), fill=(255, 255, 255))
        for i, c in enumerate([(232,74,95),(255,196,56),(98,198,89),(58,173,222),(117,89,214),(223,114,185)]):
            x, y = int(w * (0.10 + i*0.145)), int(h * (0.40 + (i % 2)*0.09))
            s = max(8, int(min(w, h)*0.045))
            d.rectangle((x, y, x+s, y+s), fill=c)
        lw = int(w * 0.78)
        l = logo.resize((lw, int(logo.height*lw/logo.width)), Image.LANCZOS)
        im.paste(l, ((w-l.width)//2, int(h*0.40)), l)
        im.save(out("sagamodern", rel), quality=92)

    bg(853, 480, "_art/backgrounds/makecode.jpg")
    bg(480, 480, "_art/backgrounds30/makecode.jpg")
    bg(480, 320, "_art/backgrounds32/makecode.jpg")
    bg(640, 480, "_art/backgrounds43/makecode.jpg")

    def lm(white, rel):
        w, h = 450, 300
        im = Image.new("RGB", (w, h), (22, 22, 22))
        d = ImageDraw.Draw(im)
        for y in range(h):
            k = y / max(1, h-1)
            d.line((0, y, w, y), fill=(int(22+14*k),)*3)
        l = logo.copy()
        if white:
            # strip the purple banner, keep only white letters + colour stripe
            px = l.load()
            for y in range(l.height):
                for x in range(l.width):
                    r, g, b, a = px[x, y]
                    if a and (r, g, b) in [(107,60,162), (92,45,145)]:
                        px[x, y] = (0, 0, 0, 0)
        lw = int(w * 0.82)
        l = l.resize((lw, int(l.height*lw/l.width)), Image.LANCZOS)
        im.paste(l, ((w-l.width)//2, (h-l.height)//2), l)
        im.save(out("sagamodern", rel), quality=93)

    lm(False, "_art/logos/color/makecode.jpg")
    lm(True, "_art/logos/white/makecode.jpg")


def switch_art():
    # 600x600 scene + big title, matching wasm4's artwork style
    W = H = 600
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / (H-1)
        d.line((0, y, W, y), fill=(int(120-20*k), int(185-35*k), int(230-5*k)))
    d.ellipse((W*0.62, 55, W*0.82, 155), fill=(255, 224, 130))
    d.polygon([(0,320),(110,240),(230,310),(360,225),(480,300),(600,245),(600,400),(0,400)], fill=(150,120,190))
    d.rectangle((0, 330, W, H), fill=(126, 62, 158))
    d.rectangle((0, 330, W, 344), fill=(92, 44, 118))
    for cx, cy, s in [(95, 90, 11), (450, 70, 9)]:
        for dx in range(-2, 3):
            for dy in range(-1, 2):
                d.rectangle((cx+dx*s, cy+dy*s, cx+dx*s+s-1, cy+dy*s+s-1), fill=(255,255,255))
    for i, c in enumerate([(232,74,95),(255,196,56),(98,198,89),(58,173,222),(117,89,214),(223,114,185)]):
        x, y = 60 + (i % 3)*190, 400 + (i//3)*90
        d.rectangle((x, y, x+34, y+34), fill=c)
    lw = int(W * 0.84)
    l = logo.resize((lw, int(logo.height*lw/logo.width)), Image.LANCZOS)
    im.paste(l, ((W-l.width)//2, 250), l)
    im.save(out("switch", "_art/artwork/makecode.jpg"), quality=93)
    shutil.copy(out("switch", "_art/artwork/makecode.jpg"), out("saganx", "_art/art/makecode.jpg"))


def replica_svg():
    # Pure-path SVG: potrace the white letters, recolour grey, prepend 4-colour squares.
    if not POTRACE.exists():
        print("potrace not found -- keeping checked-in replica SVG")
        return
    TMP.mkdir(exist_ok=True)
    mono = Image.new("L", logo.size, 255)
    sp, op = logo.load(), mono.load()
    for y in range(logo.height):
        for x in range(logo.width):
            r, g, b, a = sp[x, y]
            if a > 128 and r > 200 and g > 200 and b > 200:
                op[x, y] = 0
    pbm = TMP / "makecode-mono.pbm"
    svg = TMP / "makecode-path.svg"
    mono.save(pbm)
    subprocess.run([str(POTRACE), "-s", "-o", str(svg), str(pbm)], check=True)
    text = svg.read_text(encoding="utf-8").replace('fill="#000000"', 'fill="#c6c7c6"')
    rects = []
    for i, c in enumerate(["#f25022", "#80ba01", "#ffb902", "#02a4ef"]):
        x, y = 15 + (i % 2)*75, 56 + (i//2)*75
        rects.append(f'<path fill="{c}" d="M{x} {y} h65 v65 h-65 z"/>')
    import re
    text = re.sub(r'(<g transform="[^\n]*\n)', lambda m: "\n".join(rects) + "\n" + m.group(1), text, count=1)
    out("replica", "logos/makecode.svg").write_text(text, encoding="utf-8")
    shutil.rmtree(TMP)


if __name__ == "__main__":
    plain_logos()
    sagabox_character()
    sagamodern()
    switch_art()
    replica_svg()
    print("generated:", ASSETS)
