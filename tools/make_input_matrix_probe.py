#!/usr/bin/env python3
"""make_input_matrix_probe.py — 生成"全端口全按键矩阵"探针卡带（.pxt64）

make_multi_probe.py 只监听每个玩家的 A，覆盖不了 B/四方向，也抓不出
「port N 的键串到别的玩家」这类错位。本卡带画 4 行（玩家）× 6 列（按键）
的 sprite 网格：

    列 0..5 = A, B, LEFT, RIGHT, UP, DOWN
    行 0..3 = controller.player1 .. player4

初始每格白色 sprite；对应键 Pressed 时把该格染成玩家色
（P1 红 2 / P2 黄 5 / P3 绿 7 / P4 蓝 8）。用 sprite 而不是 screen.fillRect
是因为后者画在 onUpdate 里会被场景渲染覆盖（实测全黑）。

于是 4×6=24 条 golden 逐键断言「RetroPad port N 的某个键 → MakeCode
controller.player(N+1) 的对应键」，任一端口错位、任一按键映射漂移都会让
对应格子变色，末帧哈希立刻红。

配合 tools/libretro_host.py --port=N --press=KEY 使用。

用法：
  python tools/make_input_matrix_probe.py [输出路径]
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

CELL_W, CELL_H = 16, 18
X0, Y0 = 28, 25
ROW_GAP = 22
PLAYER_COLORS = [2, 5, 7, 8]  # 红/黄/绿/蓝
KEYS = ["A", "B", "left", "right", "up", "down"]


def build_ts() -> str:
    lines = [
        "// 全端口全按键矩阵探针：4 玩家 × 6 键，按下时对应 sprite 格子亮起。",
        "// 列 = A/B/LEFT/RIGHT/UP/DOWN，行 = player1..player4。",
        "scene.setBackgroundColor(0)",
        "let cells: Sprite[] = []",
        "for (let i = 0; i < 24; i++) {",
        f"    let s = sprites.create(image.create({CELL_W}, {CELL_H}), SpriteKind.Player)",
        f"    s.x = {X0} + (i % 6) * {CELL_W}",
        f"    s.y = {Y0} + Math.floor(i / 6) * {ROW_GAP}",
        "    s.image.fill(1)",
        "    cells.push(s)",
        "}",
    ]
    for p in range(4):
        obj = "controller" if p == 0 else f"controller.player{p + 1}"
        color = PLAYER_COLORS[p]
        for k, key in enumerate(KEYS):
            idx = p * 6 + k
            lines += [
                f"{obj}.{key}.onEvent(ControllerButtonEvent.Pressed, function () {{",
                f"    cells[{idx}].image.fill({color})",
                "})",
            ]
    return "\n".join(lines) + "\n"


MATRIX_JSON = """{
    "name": "input_matrix_probe",
    "description": "makecode_arcade 4-port full key matrix probe",
    "dependencies": {
        "device": "*"
    },
    "files": [
        "main.ts"
    ],
    "target": { "name": "input_matrix_probe" }
}
"""


def main():
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = argv[0] if argv else os.path.join(CORE_ROOT, "out", "pxt64", "input_matrix_probe.pxt64")
    if not os.path.isfile(P.PXT_JS):
        raise SystemExit(f"pxt core not found: {P.PXT_JS}\n先运行 tools/vm-build/setup_toolchain.sh")

    src = os.path.join(P.TARGET, "proj_ping")
    proj = os.path.join(P.TARGET, "proj_input_matrix_probe")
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
        f.write(build_ts())
    with open(os.path.join(proj, "pxt.json"), "w", encoding="utf8", newline="\n") as f:
        f.write(MATRIX_JSON)
    print("[2/3] 写入全按键矩阵探针 main.ts（4×6=24 格 sprite）")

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
    print(f"[3/3] 全按键矩阵探针卡带 -> {out} ({os.path.getsize(out)} 字节)")


if __name__ == "__main__":
    main()
