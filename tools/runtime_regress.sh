#!/usr/bin/env bash
# runtime_regress.sh — 在真实目标位宽进程里跑核心行为回归。
#
# 用法：tools/runtime_regress.sh <core.so> [输出目录]
#
# 不只是"能 dlopen"：golden 三例、二次加载的像素格式重协商、panic 自愈、
# 已知崩溃夹具都在当前 Python/核心同为 32 位或 64 位的进程里执行。
# 32 位 CI 必须用 i386 Python 加载 i386 核心；64 位 Python 载 32 位核心会
# 直接报 wrong ELF class，那不是核心失败。
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJ="$(cd "$HERE/.." && pwd)"
CORE="${1:?usage: tools/runtime_regress.sh <core.so> [outdir]}"
OUT="${2:-$PROJ/out/runtime-regress}"
PY="${PYTHON:-python3}"

[ -f "$CORE" ] || { echo "找不到核心：$CORE" >&2; exit 2; }
command -v "$PY" >/dev/null 2>&1 || { echo "找不到 $PY" >&2; exit 2; }

mkdir -p "$OUT"
rm -rf "$OUT/bmp" "$OUT/reinit" "$OUT/panic" "$OUT/crash-scale" "$OUT/crash-idiv"

echo "== 运行时位宽 =="
"$PY" - "$CORE" <<'PY'
import ctypes
import struct
import sys
print(f"Python pointer size: {struct.calcsize('P') * 8} bit")
lib = ctypes.CDLL(sys.argv[1])
print(f"core loaded: {lib._name}")
PY

echo "== golden 三例 =="
"$PROJ/tools/ci_regress.sh" "$CORE" --bmp-dir "$OUT/bmp"

echo "== 二次加载：unload -> deinit -> init -> load =="
"$PY" "$PROJ/tools/libretro_host.py" "$CORE" "$PROJ/tools/fixtures/ping.pxt64" \
  300 --turbo --reinit=2 --data-dir="$OUT/reinit" 2>&1 | tee "$OUT/reinit.log"
mapfile -t hashes < <(sed -n 's/^\(FINAL\|REOPEN\)-FRAME-HASH \([0-9a-f]\{32\}\).*/\2/p' "$OUT/reinit.log")
[ "${#hashes[@]}" -eq 3 ] || { echo "期望 3 轮末帧哈希，实际 ${#hashes[@]}" >&2; exit 1; }
[ "$(printf '%s\n' "${hashes[@]}" | sort -u | wc -l)" -eq 1 ] || {
  echo "三轮末帧哈希不一致：${hashes[*]}" >&2; exit 1;
}
want=$(awk -F'|' '$1 ~ /ping\.pxt64/ {print $4}' "$PROJ/tools/fixtures/golden-frames.txt" | tr -d '\r')
[ "${hashes[0]}" = "$want" ] || { echo "重载哈希 ${hashes[0]} != 基线 $want" >&2; exit 1; }
nfmt=$(grep -c 'SET_PIXEL_FORMAT = 2' "$OUT/reinit.log" || true)
[ "$nfmt" -ge 6 ] || { echo "像素格式只协商 $nfmt 次（应为 6）" >&2; exit 1; }
echo "三轮一致 ${hashes[0]}；SET_PIXEL_FORMAT=$nfmt"

echo "== panic 自愈 =="
"$PY" "$PROJ/tools/libretro_host.py" "$CORE" "$PROJ/tools/fixtures/panic.pxt64" \
  400 --turbo --data-dir="$OUT/panic" 2>&1 | tee "$OUT/panic.log"
trace=$(find "$OUT/panic" -name mca_trace.log -type f -print -quit)
[ -n "$trace" ] || { echo "panic 回归没有生成 trace" >&2; exit 1; }
grep -Eq 'panic [0-9]+ (seen at main loop|after exec_loop) -> cleanup and exit' "$trace" || {
  echo "panic 未走主循环收尾" >&2; tail -40 "$trace"; exit 1;
}
grep -q 'auto restart (1/3)' "$trace" || { echo "panic 后没有自动重启" >&2; tail -40 "$trace"; exit 1; }
grep -q 'starting fresh vm' "$trace" || { echo "panic 后没有重建 VM" >&2; tail -40 "$trace"; exit 1; }
grep -q 'auto restart limit reached' "$trace" || { echo "panic 自动重启没有上限" >&2; tail -40 "$trace"; exit 1; }
echo "panic 清理、自动重启与重启上限均通过"

echo "== 已知崩溃夹具 =="
for cart in crash-scale crash-idiv; do
  "$PY" "$PROJ/tools/libretro_host.py" "$CORE" "$PROJ/tools/fixtures/$cart.pxt64" \
    600 --turbo --press=A --press-at=60 --data-dir="$OUT/$cart" \
    2>&1 | tee "$OUT/$cart.log"
  grep -q 'FINAL-FRAME-HASH' "$OUT/$cart.log" || { echo "$cart 没产出末帧" >&2; exit 1; }
done

echo "运行时行为回归全部通过"
