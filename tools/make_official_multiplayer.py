#!/usr/bin/env python3
"""make_official_multiplayer.py — 从 MakeCode 官方多人游戏页拉取工程并编译成 .pxt64

默认构建 Galga（官方四人版，工程 id 30109-56141-39339-34478）。
源码通过 MakeCode 公开 API 获取，不依赖浏览器或本地编辑器；构建复用
makecode_arcade_cartconv 的 pxt 工具链，与 make_multi_probe.py 同路径。

用法：
  python tools/make_official_multiplayer.py [输出路径] [--id=工程id] [--source=本地json]

默认输出 tools/fixtures/Galga4P-official.pxt64（入库，供回归与真机试玩）。
离线复用已有源码时传 --source=路径，跳过网络请求。
"""

import argparse
import json
import os
import shutil
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

CORE_ROOT = os.path.dirname(HERE)
CONV_TOOLS = os.environ.get("MCA_CONV_REPO") or os.path.join(
    os.path.dirname(CORE_ROOT), "makecode_arcade_cartconv", "tools")
sys.path.insert(0, CONV_TOOLS)

import png2pxt64 as P  # noqa: E402

DEFAULT_ID = "30109-56141-39339-34478"          # Galga Multiplayer（官方 4 人版）
API_TEMPLATE = "https://arcade.makecode.com/api/{project_id}/text"


def fetch_source(project_id):
    """从 MakeCode API 取工程全部文件（JSON: 文件名 -> 源码文本）。"""
    url = API_TEMPLATE.format(project_id=project_id)
    req = urllib.request.Request(url, headers={"User-Agent": "mca-cartbuild/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read()
    files = json.loads(raw.decode("utf8"))
    if not isinstance(files, dict) or "main.ts" not in files:
        raise SystemExit(f"API 返回内容不是工程源码：{url}")
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", nargs="?",
                    default=os.path.join(HERE, "fixtures", "Galga4P-official.pxt64"))
    ap.add_argument("--id", default=DEFAULT_ID, help="MakeCode 工程 id")
    ap.add_argument("--source", help="本地工程 JSON 文件（离线复用）")
    args = ap.parse_args()

    if not os.path.isfile(P.PXT_JS):
        raise SystemExit(f"pxt core not found: {P.PXT_JS}\n先运行 tools/vm-build/setup_toolchain.sh")

    if args.source:
        print(f"[1/4] 读取本地源码 {args.source}")
        with open(args.source, encoding="utf8") as f:
            files = json.load(f)
    else:
        print(f"[1/4] 获取官方工程 {args.id}")
        files = fetch_source(args.id)

    src = os.path.join(P.TARGET, "proj_ping")
    if not os.path.isdir(os.path.join(src, "pxt_modules")):
        raise SystemExit(f"{src}/pxt_modules 不存在：先在 makecode_arcade_cartconv 里跑一次转换")

    proj = os.path.join(P.TARGET, "proj_galga_official")
    if not os.path.isdir(os.path.join(proj, "pxt_modules")):
        print(f"[2/4] 从 proj_ping 复制依赖缓存 -> {proj}")
        if os.path.isdir(proj):
            shutil.rmtree(proj)
        shutil.copytree(src, proj)
    else:
        print(f"[2/4] 复用已有工程 {proj}")

    # 清掉旧 built/，避免 pxt 复用上一版二进制（踩过：时间戳不变、哈希不更新）
    built = os.path.join(proj, "built")
    if os.path.isdir(built):
        shutil.rmtree(built)

    for name, content in files.items():
        rel = os.path.normpath(name.replace("/", os.sep))
        if rel.startswith("..") or os.path.isabs(rel):
            raise SystemExit(f"非法工程文件路径：{name}")
        dst = os.path.join(proj, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf8", newline="\n") as f:
            f.write(content)
    print(f"[3/4] 写入 {len(files)} 个工程文件，开始 pxt build")

    proc = P.run_pxt(["build", "--hwvariant", "vm"], proj)
    image = os.path.join(proj, "built", "binary.pxt64")
    if not os.path.isfile(image) and P.ensure_docker_stub(proj):
        print("      补齐 docker 占位产物后重试")
        proc = P.run_pxt(["build", "--hwvariant", "vm"], proj)
    if not os.path.isfile(image):
        sys.stderr.write((proc.stdout or "")[-3000:] + "\n" + (proc.stderr or "")[-3000:])
        raise SystemExit("[4/4] pxt build 失败")

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    shutil.copyfile(image, args.output)
    print(f"[4/4] 官方四人卡带 -> {args.output} ({os.path.getsize(args.output)} 字节)")


if __name__ == "__main__":
    main()
