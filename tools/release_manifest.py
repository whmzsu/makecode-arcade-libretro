#!/usr/bin/env python3
"""精确校验发版资产清单，并生成带 SHA256 的 MANIFEST.json。

用法：
  python3 tools/release_manifest.py <release目录> <platform目录> <libretro_core.cpp>
  python3 tools/release_manifest.py ... --output core/dist/release/MANIFEST.json
  python3 tools/release_manifest.py ... --manifest core/dist/release/MANIFEST.json

数量、文件名、平台二进制、.info 版本和 SHA256 都是硬断言。架构、动态依赖、
strip/build-id 等深度体检仍由 tools/verify_release.py 负责，两者互补。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

MAIN = {
    "windows-x64": "makecode_arcade_libretro.dll",
    "windows-arm64": "makecode_arcade_libretro.dll",
    "windows-x86": "makecode_arcade_libretro.dll",
    "linux-x64": "makecode_arcade_libretro.so",
    "linux-arm64": "makecode_arcade_libretro.so",
    "linux-x86": "makecode_arcade_libretro.so",
    "linux-armhf": "makecode_arcade_libretro.so",
    "android-arm64": "makecode_arcade_libretro.so",
    "android-armv7": "makecode_arcade_libretro.so",
    "android-x86_64": "makecode_arcade_libretro.so",
    "android-x86": "makecode_arcade_libretro.so",
    "lakka-arm64": "makecode_arcade_libretro.so",
    "macos-x64": "makecode_arcade_libretro.dylib",
    "macos-arm64": "makecode_arcade_libretro.dylib",
}
DEBUGINFO = (
    "linux-x64", "linux-arm64", "linux-x86", "linux-armhf", "lakka-arm64",
)
PLATFORM = {
    "makecode_arcade_ctr.zip": (".cia", "release/platform/ctr"),
    "makecode_arcade_vita.zip": (".self", "release/platform/vita"),
    "makecode_arcade_switch.zip": (".nro", "release/platform/switch"),
}
INFO = "makecode_arcade_libretro.info"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def version_of(core_cpp: Path) -> str:
    m = re.search(r'kCoreVersion\s*=\s*"([^"]+)"',
                  core_cpp.read_text(encoding="utf8"))
    if not m:
        raise ValueError(f"{core_cpp} 找不到 kCoreVersion")
    return m.group(1)


def expected_names() -> set[str]:
    names = {f"makecode_arcade_{p}.zip" for p in MAIN}
    names |= {f"makecode_arcade_{p}-debuginfo.zip" for p in DEBUGINFO}
    names |= set(PLATFORM)
    return names


def check_exact(directory: Path, expected: set[str], label: str,
                ignore: set[str] | None = None) -> list[Path]:
    if not directory.is_dir():
        raise ValueError(f"{label}目录不存在：{directory}")
    ignored = ignore or set()
    actual = {p.name for p in directory.iterdir()
              if p.is_file() and p.name not in ignored}
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing or extra:
        parts = []
        if missing:
            parts.append("缺少 " + ", ".join(missing))
        if extra:
            parts.append("多余 " + ", ".join(extra))
        raise ValueError(f"{label}清单不精确：" + "；".join(parts))
    return [directory / n for n in sorted(expected)]


def check_info(z: zipfile.ZipFile, path: Path, version: str) -> None:
    try:
        text = z.read(INFO).decode("utf8")
    except KeyError as exc:
        raise ValueError(f"{path.name} 缺 {INFO}") from exc
    m = re.search(r'display_version\s*=\s*"([^"]+)"', text)
    if not m or m.group(1) != version:
        got = m.group(1) if m else "缺失"
        raise ValueError(f"{path.name} 的 .info 版本 {got} != {version}")
    if 'supported_extensions = "pxt64"' not in text:
        raise ValueError(f"{path.name} 的 .info 缺 supported_extensions=pxt64")


def build_manifest(release: Path, platform: Path, version: str) -> dict:
    expected_main = {f"makecode_arcade_{p}.zip" for p in MAIN}
    expected_dbg = {f"makecode_arcade_{p}-debuginfo.zip" for p in DEBUGINFO}
    release_files = check_exact(release, expected_main | expected_dbg, "release",
                                ignore={"MANIFEST.json"})
    platform_files = check_exact(platform, set(PLATFORM), "platform")
    by_name = {p.name: p for p in release_files}
    assets: list[dict] = []

    for plat, core in MAIN.items():
        path = by_name[f"makecode_arcade_{plat}.zip"]
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if core not in names:
                raise ValueError(f"{path.name} 缺核心二进制 {core}，实际 {sorted(names)}")
            if any(n.lower().endswith((".pdb", ".lib", ".exp")) for n in names):
                raise ValueError(f"{path.name} 混入调试/导入库文件")
            check_info(z, path, version)
        assets.append(asset(path, "release/" + path.name, "main", plat))

    for plat in DEBUGINFO:
        path = by_name[f"makecode_arcade_{plat}-debuginfo.zip"]
        core = MAIN[plat]
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if core not in names:
                raise ValueError(f"{path.name} 缺调试核心 {core}")
            if "BUILD.txt" not in names:
                raise ValueError(f"{path.name} 缺 BUILD.txt")
        assets.append(asset(path, "release/" + path.name, "debuginfo", plat))

    for path in platform_files:
        suffix, plat = PLATFORM[path.name]
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if not any(n.endswith(suffix) for n in names):
                raise ValueError(f"{path.name} 缺 {suffix} 平台核心")
            if INFO not in names:
                raise ValueError(f"{path.name} 缺 {INFO}")
            check_info(z, path, version)
        assets.append(asset(path, "platform/" + path.name, "platform", plat))

    return {
        "schema_version": 1,
        "core_version": version,
        "counts": {"main": len(MAIN), "debuginfo": len(DEBUGINFO), "platform": len(PLATFORM)},
        "assets": assets,
    }


def asset(path: Path, rel: str, role: str, platform: str) -> dict:
    return {
        "path": rel,
        "role": role,
        "platform": platform,
        "size": path.stat().st_size,
        "sha256": sha256(path),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("release", type=Path)
    ap.add_argument("platform", type=Path)
    ap.add_argument("core_cpp", type=Path)
    ap.add_argument("--output", type=Path, help="校验通过后写入manifest")
    ap.add_argument("--manifest", type=Path, help="校验已有manifest与当前资产一致")
    ap.add_argument("--tag", help="发版 tag（core-vX.Y.Z[-test]），与源码版本硬比对")
    args = ap.parse_args()
    try:
        version = version_of(args.core_cpp)
        if args.tag:
            if not args.tag.startswith("core-v"):
                raise ValueError(f"非法发版 tag：{args.tag}")
            tag_version = args.tag[len("core-v"):].split("-", 1)[0]
            if tag_version != version:
                raise ValueError(f"tag 版本 {tag_version} != 源码版本 {version}")
        manifest = build_manifest(args.release, args.platform, version)
        if args.manifest:
            actual = json.loads(args.manifest.read_text(encoding="utf8"))
            if actual != manifest:
                raise ValueError(f"manifest与当前资产不一致：{args.manifest}")
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            tmp = args.output.with_name(args.output.name + ".tmp")
            tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf8")
            tmp.replace(args.output)
            print(f"manifest已写入 {args.output}")
        print(f"PASS: {version} / {len(MAIN)} 主包 + {len(DEBUGINFO)} debuginfo + "
              f"{len(PLATFORM)} 平台包；{len(manifest['assets'])} 个 SHA256")
        return 0
    except (ValueError, OSError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
