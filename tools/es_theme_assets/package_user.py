#!/usr/bin/env python3
"""Build the end-user zip: dist/mca-es-themes-v1.zip.

Contents (flat, ready to unzip on a handheld):
  mca-es-themes-v1/
    install.sh        <- device_install.sh
    使用说明.txt
    assets/...        <- all theme assets, paths preserved
"""
import shutil
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DIST = ROOT / "dist"
OUT = DIST / "mca-es-themes-v1.zip"
NAME = "mca-es-themes-v1"

DIST.mkdir(exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    z.write(HERE / "device_install.sh", f"{NAME}/install.sh")
    z.write(HERE / "使用说明.txt", f"{NAME}/使用说明.txt")
    z.write(HERE / "es_systems_makecode.xml", f"{NAME}/es_systems_makecode.xml")
    for path in sorted((HERE / "assets").rglob("*")):
        if path.is_file():
            z.write(path, f"{NAME}/{path.relative_to(HERE).as_posix()}")

files = zipfile.ZipFile(OUT).namelist()
print(f"wrote {OUT.relative_to(ROOT)}  ({len(files)} files, {OUT.stat().st_size} bytes)")
print("top-level:", [f for f in files if f.count("/") == 1])
