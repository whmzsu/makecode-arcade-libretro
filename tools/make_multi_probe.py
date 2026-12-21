#!/usr/bin/env python3
"""make_multi_probe.py — 生成"本地多人按键探针"卡带（.pxt64）

每个玩家的 A 键把屏幕刷成不同颜色，用末帧颜色断言
「RetroPad port N 的 A → MakeCode controller.player(N+1).A」的映射：

    port 0 (P1) 按 A -> 红(2)      port 1 (P2) 按 A -> 黄(5)
    port 2 (P3) 按 A -> 绿(7)      port 3 (P4) 按 A -> 蓝(8)
    无输入              -> 白(1)

配合 tools/libretro_host.py --port=N --press=A 使用。
生成后同步到工具机即可用既有 libretro_host / ci_regress 流程验证。

用法：
  python tools/make_multi_probe.py [输出路径]
"""

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

CORE_ROOT = os.path.dirname(HERE)
CONV_TOOLS = os.environ.get("MCA_CONV_REPO") or os.path.join(
    os.path.dirname(CORE_ROOT), "makecode_arcade_cartconv", "tools")
sys.path.insert(0, CONV_TOOLS)

import png2pxt64 as P  # noqa: E402

# 每个玩家 A 键刷不同颜色；player2-4 用 controller.playerN API。
MULTI_TS = """// 本地多人按键探针：每个玩家的 A 键把背景刷成不同颜色。
scene.setBackgroundColor(1)   // 白 = 启动 / 无输入

controller.A.onEvent(ControllerButtonEvent.Pressed, function () {
    scene.setBackgroundColor(2)   // P1 A -> 红
})
controller.player2.A.onEvent(ControllerButtonEvent.Pressed, function () {
    scene.setBackgroundColor(5)   // P2 A -> 黄
})
controller.player3.A.onEvent(ControllerButtonEvent.Pressed, function () {
    scene.setBackgroundColor(7)   // P3 A -> 绿
})
controller.player4.A.onEvent(ControllerButtonEvent.Pressed, function () {
    scene.setBackgroundColor(8)   // P4 A -> 蓝
})
"""

MULTI_JSON = """{
    "name": "multi_probe",
    "description": "makecode_arcade local multiplayer probe",
    "dependencies": {
        "device": "*"
    },
    "files": [
        "main.ts"
    ],
    "target": { "name": "multi_probe" }
}
"""


def main():
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = argv[0] if argv else os.path.join(CORE_ROOT, "out", "pxt64", "multi_probe.pxt64")
    if not os.path.isfile(P.PXT_JS):
        raise SystemExit(f"pxt core not found: {P.PXT_JS}\n先运行 tools/vm-build/setup_toolchain.sh")

    src = os.path.join(P.TARGET, "proj_ping")
    proj = os.path.join(P.TARGET, "proj_multi_probe")
    if not os.path.isdir(os.path.join(src, "pxt_modules")):
        raise SystemExit(f"{src}/pxt_modules 不存在：先在 makecode_arcade_cartconv 里跑一次转换")

    if not os.path.isdir(os.path.join(proj, "pxt_modules")):
        print(f"[1/3] 从 proj_ping 复制依赖缓存 -> {proj}")
        if os.path.isdir(proj):
            shutil.rmtree(proj)
        shutil.copytree(src, proj)
    else:
        print(f"[1/3] 复用已有工程 {proj}")

    with open(os.path.join(proj, "main.ts"), "w", encoding="utf8", newline="\n") as f:
        f.write(MULTI_TS)
    with open(os.path.join(proj, "pxt.json"), "w", encoding="utf8", newline="\n") as f:
        f.write(MULTI_JSON)
    print("[2/3] 写入多人探针 main.ts")

    proc = P.run_pxt(["build", "--hwvariant", "vm"], proj)
    image = os.path.join(proj, "built", "binary.pxt64")
    if not os.path.isfile(image) and P.ensure_docker_stub(proj):
        print("      补齐 docker 占位产物后重试")
        proc = P.run_pxt(["build", "--hwvariant", "vm"], proj)
    if not os.path.isfile(image):
        sys.stderr.write((proc.stdout or "")[-3000:] + "\n" + (proc.stderr or "")[-3000:])
        raise SystemExit("[3/3] pxt build 失败")

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    shutil.copyfile(image, out)
    print(f"[3/3] 多人探针卡带 -> {out} ({os.path.getsize(out)} 字节)")


if __name__ == "__main__":
    main()
