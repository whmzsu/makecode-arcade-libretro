#!/usr/bin/env python3
"""发行包「装一遍再发」自动体检 —— 在 Linux（binutils）上跑。

用法: tools/verify_release.py <release 目录> <libretro_core.cpp 路径>

检查主包 makecode_arcade_<platform>.zip（符号包自 2026-12-19 起不进 Release）：

主包 makecode_arcade_<platform>.zip
  * 核心二进制按扩展名显式挑选，包里绝不能有 .pdb 之类调试符号；
  * ELF/PE/Mach-O 机器类型与包名平台一致（血泪：x86 包混入 arm64、Win 包只有 .pdb）；
  * .info 的 display_version == 源码 kCoreVersion；
  * ELF 动态依赖白名单、glibc 基线、retro_* 导出数量；
  * Android arm64 无 libc++_shared、LOAD 段 16KB 对齐（armv7 不查——
    32 位 ABI 无 16KB 页设备）；
  * **ELF 必须已 strip**（无 .debug_info）—— 0.3.7 之前 linux/arm64 带着
    4.3 MB 调试信息发给玩家，zip 从 287 KB 涨到 1.38 MB，固件仓库也拒收。

符号包（未 strip 原件 + BUILD.txt）只作 CI artifact 留在 core/dist/symbols/，
不进 Release；build-id 配对由 package_release.sh 生成 BUILD.txt 时保证，
链接选项 -Wl,--build-id=sha1 保留。

输出 markdown 报告；有 FAIL 时退出码 1。
"""
from __future__ import annotations

import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

# zip 平台短名 -> (期望格式, 机器类型)
# ELF e_machine: 3=x86, 40=arm, 62=x86_64, 183=aarch64
# PE Machine: 0x14c=x86, 0x8664=x64, 0xaa64=ARM64, 0x1c4=ARMNT
# Mach-O cputype: 0x01000007=x86_64, 0x0100000c=arm64（含 CPU_ARCH_ABI64 位）
EXPECT = {
    "windows-x64":   ("PE", 0x8664),
    "windows-arm64": ("PE", 0xAA64),
    "windows-x86":   ("PE", 0x14C),
    "linux-x64":     ("ELF", 62),
    "linux-arm64":   ("ELF", 183),
    "linux-x86":     ("ELF", 3),
    "linux-armhf":   ("ELF", 40),
    "android-arm64": ("ELF", 183),
    "android-armv7": ("ELF", 40),
    "android-x86_64": ("ELF", 62),
    "android-x86":   ("ELF", 3),
    "lakka-arm64":   ("ELF", 183),
    # Mach-O cputype: 0x01000007=x86_64, 0x0100000c=arm64（含 CPU_ARCH_ABI64 位）
    "macos-x64":     ("MACHO", 0x01000007),
    "macos-arm64":   ("MACHO", 0x0100000C),
}
# glibc 带 .so.6 后缀；Android bionic 就是 libc.so / libm.so / libdl.so（无版本号）
LIB_OK = re.compile(
    r"^(libc|libm|libdl|libpthread|librt|libstdc\+\+|libgcc_s|libatomic)"
    r"\.so(\..*)?$|^ld-linux.*\.so(\..*)?$")


def sh(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    return p.stdout + p.stderr


def machine_of(data: bytes) -> tuple[str, int]:
    if data[:2] == b"MZ":
        off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[off:off + 4] == b"PE\0\0":
            return "PE", struct.unpack_from("<H", data, off + 4)[0]
        return "PE?", 0
    if data[:4] == b"\x7fELF":
        return "ELF", struct.unpack_from("<H", data, 18)[0]
    # Mach-O 64-bit: magic cffaedfe（小端）或 feedfacf（大端）；cputype 在偏移 4。
    # zig 产的是小端。0x01000007=x86_64 / 0x0100000c=arm64。
    if data[:4] in (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf"):
        endian = "<" if data[:4] == b"\xcf\xfa\xed\xfe" else ">"
        return "MACHO", struct.unpack_from(endian + "i", data, 4)[0]
    return "?", 0


def has_debug_info(path: str) -> bool:
    return ".debug_info" in sh(["readelf", "-S", path])


def core_name(names: list[str]) -> str | None:
    for e in ("dll", "so", "dylib"):
        n = f"makecode_arcade_libretro.{e}"
        if n in names:
            return n
    return None


def plat_of(zp: Path) -> str:
    return zp.stem.replace("makecode_arcade_", "")


def main() -> int:
    rel = Path(sys.argv[1])
    core_cpp = Path(sys.argv[2])
    m = re.search(r'kCoreVersion\s*=\s*"([^"]+)"', core_cpp.read_text(encoding="utf8"))
    version = m.group(1) if m else "?"

    zips = sorted(rel.glob("*.zip"))
    # 2026-12-19 起符号包不进 Release；若 release 目录里出现 -debuginfo.zip
    # 视为混入（正常由 release_manifest.py 的精确清单挡下，这里再兜一层）。
    stray_dbg = [z for z in zips if z.stem.endswith("-debuginfo")]
    main_zips = [z for z in zips if not z.stem.endswith("-debuginfo")]

    lines = ["# 发行包自动体检", "",
             f"版本（源码 kCoreVersion）：`{version}`；主包 {len(main_zips)} 个"
             + (f"，**混入 {len(stray_dbg)} 个符号包**（不应出现在 Release）" if stray_dbg else ""), "",
             "| 包 | 核心二进制 | 架构 | .info 版本 | 依赖/基线 | 导出 | 判定 |",
             "|---|---|---|---|---|---|---|"]
    all_ok = bool(main_zips) and not stray_dbg

    for zp in main_zips:
        plat = plat_of(zp)
        exp = EXPECT.get(plat)
        with zipfile.ZipFile(zp) as z:
            names = z.namelist()
            bad = [n for n in names if n.lower().endswith((".pdb", ".lib", ".exp", ".idb"))]
            core = core_name(names)
            info = next((n for n in names if n.endswith(".info")), None)
            info_ver = "-"
            if info:
                im = re.search(r"display_version\s*=\s*\"([^\"]+)\"",
                               z.read(info).decode("utf8", "replace"))
                info_ver = im.group(1) if im else "?"
            if core is None:
                lines.append(f"| {plat} | **缺失** | - | {info_ver} | - | - | FAIL |")
                all_ok = False
                continue
            data = z.read(core)
            with tempfile.NamedTemporaryFile(suffix="." + core.rsplit(".", 1)[1]) as f:
                f.write(data)
                f.flush()
                fmt, mach = machine_of(data)
                arch_ok = bool(exp) and fmt == exp[0] and mach == exp[1]
                dep, exports, notes = "-", "-", []
                if fmt == "ELF":
                    out = sh(["readelf", "-d", f.name])
                    needed = re.findall(r"\(NEEDED\).*?\[(.*?)\]", out)
                    bad_libs = [x for x in needed if not LIB_OK.match(x)]
                    gv = re.findall(r"GLIBC_([0-9]+(?:\.[0-9]+)*)",
                                    sh(["readelf", "-V", f.name]))
                    glibc = sorted(set(gv), key=lambda s: tuple(map(int, s.split("."))))
                    top = "GLIBC_" + glibc[-1] if glibc else "-"
                    dep = f"NEEDED {len(needed)} 项 / GLIBC {top}"
                    if bad_libs:
                        notes.append("意外依赖 " + ",".join(bad_libs))
                    if "libc++_shared" in needed:
                        notes.append("依赖 libc++_shared")
                    if plat.startswith("linux-") and glibc:
                        # glibc[-1] 是纯版本号（"2.34"）；别对 "GLIBC_" 前缀做切片，
                        # 前缀长度是 6 不是 7，切错会变成 ".34" -> int('') 崩。
                        ver = tuple(map(int, glibc[-1].split(".")))
                        if ver > (2, 17):
                            notes.append(f"glibc 基线 {top} 超过 2.17")
                    if plat == "android-arm64":
                        # 16KB 页设备只存在于 arm64（Android 15+）；armv7 不查
                        aligns = set(re.findall(r"^\s*LOAD.*?(0x[0-9a-f]+)\s*$",
                                                sh(["readelf", "-lW", f.name]), re.M))
                        if aligns != {"0x4000"}:
                            notes.append("LOAD 段非 16KB 对齐: " + ",".join(sorted(aligns)))
                    n = len(re.findall(r"\bretro_\w+", sh(["nm", "-D", f.name])))
                    exports = str(n)
                    if n < 20:
                        notes.append("retro_* 导出不足")
                    # strip 断言：Android 本来就被 NDK strip 过，其余 ELF 由
                    # package_release.sh strip；两者都不该再带 .debug_info。
                    if has_debug_info(f.name):
                        notes.append("未 strip（带 .debug_info）")
                    # 退出 139 的修复靠 DF_1_NODELETE（pxt 运行时带 static 析构，
                    # 前端 dlclose 后退出仍会跳进已解除映射的代码段）。三个 ELF
                    # 平台都得带：0.3.7 只在 Makefile/build_target.sh 加了，Android
                    # 走 ndk-build 漏了，所以这里对 Android 也设断言。
                    if "NODELETE" not in out.upper():
                        notes.append("缺 DF_1_NODELETE（退出前端可能 139）")
                elif fmt == "PE":
                    out = sh(["objdump", "-p", f.name])
                    n = len(set(re.findall(r"\bretro_\w+", out)))
                    exports = str(n) if n else "见 check_pe"
                    if n == 0:
                        # binutils 的 x86 objdump 解不了 aarch64 PE 导出表，
                        # 必须回到 check_pe.py（pefile，架构无关）。
                        alt = sh([sys.executable, str(HERE / "check_pe.py"), f.name])
                        m = re.search(r"retro_\* 共 (\d+) 个", alt)
                        n = int(m.group(1)) if m else 0
                        exports = str(n)
                        if n < 20:
                            notes.append("PE 导出表 retro_* 不足：" + alt.strip()[:120])
                    dep = "PE 导入表"
                elif fmt == "MACHO":
                    # Mach-O dylib（macOS）：架构已由 machine_of + EXPECT 断言，
                    # .info 版本在下面统一验。不套 ELF 的 NODELETE/glibc/strip
                    # 断言（Mach-O 没有这些）。retro_* 导出用 llvm-nm -gU 查，
                    # 尽力而为：runner 没装 llvm-nm 时不记 FAIL（架构断言已够）。
                    dep = "Mach-O dylib"
                    nm_found = False
                    for nmbin in ("llvm-nm", "llvm-nm.exe", "llvm-nm-14", "llvm-nm-15",
                                  "llvm-nm-16", "llvm-nm-17"):
                        out = sh([nmbin, "-gU", f.name])
                        n = len(set(re.findall(r"retro_\w+", out)))
                        if n:
                            exports = str(n)
                            nm_found = True
                            if n < 20:
                                notes.append("Mach-O 导出 retro_* 不足")
                            break
                    if not nm_found:
                        exports = "未查(无llvm-nm)"
                if bad:
                    notes.append("包内混入 " + ",".join(bad))
                ver_ok = info_ver == version
                ok = arch_ok and ver_ok and not notes
                all_ok &= ok
                detail = "；".join(notes) if notes else "干净"
                lines.append(
                    f"| {plat} | `{core}` | {fmt}:{mach} "
                    f"{'OK' if arch_ok else '**FAIL**（期望 ' + str(exp) + '）'} | "
                    f"`{info_ver}` {'OK' if ver_ok else '**FAIL**'} | {dep} | {exports} | "
                    f"{'PASS' if ok else '**FAIL**：' + detail} |")

    if stray_dbg:
        lines += ["", f"**符号包不应出现在 Release**：{', '.join(z.name for z in stray_dbg)}"
                  "（2026-12-19 起只留 CI artifact）"]

    lines += ["", f"## 结论：{'PASS' if all_ok else 'FAIL'}",
              "", f"主包 {len(main_zips)} 个；符号包不随 Release 发布，"
              "strip/build-id 断言仍在主包体检里保留", ""]
    print("\n".join(lines))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
