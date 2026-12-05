#!/bin/bash
# MakeCode Arcade 掌机安装器 —— 在 ArkOS / Debian 掌机本地运行，不需要电脑、adb 或 SSH。
#
# 用法：
#   bash install.sh                  # 全部步骤
#   bash install.sh replica switch   # 只装指定主题的素材
#
# 做什么：
#   1) es_systems.cfg 没有 makecode 系统时，自动补上 ES 菜单入口（改前备份 .bak-mca）
#   2) 创建 /roms/makecode 游戏目录（无 /roms 时用 /roms2）
#   3) 给设备上已安装的 es-theme-* 补 MakeCode 图标/背景素材
#   4) 检查 RetroArch 核心是否已装，没装只提示不阻断
#   5) 重启 EmulationStation
#
# 不适用：muOS（自己的主题体系）；Android 设备（没有 EmulationStation）。
set -e

HERE=$(cd "$(dirname "$0")" && pwd)
CFG=/etc/emulationstation/es_systems.cfg
B=/etc/emulationstation/themes
TMPL="$HERE/es_systems_makecode.xml"

if [ "$(id -u)" -ne 0 ]; then
    if command -v sudo >/dev/null 2>&1; then
        echo "需要 root 权限，尝试 sudo ..."
        exec sudo bash "$0" "$@"
    fi
    echo "请用 root 运行：su -  然后  bash $0"
    exit 1
fi

if [ ! -f "$TMPL" ] || [ ! -d "$HERE/assets" ]; then
    echo "错误：包不完整（缺 assets/ 或 es_systems_makecode.xml），请完整解压 zip。"
    exit 1
fi

echo "=== MakeCode Arcade 掌机安装 ==="

# ---- 0. 运行环境探测 ----
ROMS=""
[ -d /roms ] && ROMS=/roms
[ -z "$ROMS" ] && [ -d /roms2 ] && ROMS=/roms2

COREDIR=""
for d in /home/ark/.config/retroarch/cores "$HOME/.config/retroarch/cores"; do
    [ -d "$d" ] && { COREDIR="$d"; break; }
done

# ---- 1. ES 菜单入口 ----
if [ ! -f "$CFG" ]; then
    echo "跳过系统入口：找不到 $CFG（不是 EmulationStation 固件？）"
elif grep -q '<name>makecode</name>' "$CFG"; then
    echo "系统入口：已存在 makecode，跳过"
else
    cp "$CFG" "$CFG.bak-mca"
    T="$TMPL"
    if [ -n "$COREDIR" ]; then
        T="$HERE/.mca_tmpl"
        sed "s|/home/ark/.config/retroarch/cores|$COREDIR|g" "$TMPL" > "$T"
    fi
    if [ -n "$ROMS" ]; then
        T2="$HERE/.mca_tmpl2"
        sed "s|/roms/makecode|$ROMS/makecode|g" "$T" > "$T2"
        T="$T2"
    fi
    # 在 </systemList> 之前插入（awk 比 sed 的 r 命令更通用，busybox 也支持）
    awk -v tmpl="$T" '
        /<\/systemList>/ && !done {
            while ((getline line < tmpl) > 0) print line
            close(tmpl); done=1
        }
        { print }
    ' "$CFG" > "$CFG.new" && mv "$CFG.new" "$CFG"
    rm -f "$HERE/.mca_tmpl" "$HERE/.mca_tmpl2"
    chmod 777 "$CFG"
    echo "系统入口：已添加（备份在 $CFG.bak-mca）"
fi

# ---- 2. 游戏目录 ----
if [ -n "$ROMS" ]; then
    if [ -d "$ROMS/makecode" ]; then
        echo "游戏目录：$ROMS/makecode 已存在"
    else
        mkdir -p "$ROMS/makecode"
        chmod 777 "$ROMS/makecode"
        echo "游戏目录：已创建 $ROMS/makecode（把 .pxt64 卡带放这里）"
    fi
else
    echo "游戏目录：未找到 /roms 或 /roms2，请手动创建后放入 .pxt64 卡带"
fi

# ---- 3. 主题素材 ----
if [ ! -d "$B" ]; then
    echo "跳过素材：找不到 $B"
else
    if [ "$#" -gt 0 ]; then
        THEMES=("$@")
    else
        THEMES=()
        for d in "$HERE"/assets/es-theme-*; do
            [ -d "$d" ] || continue
            THEMES+=("$(basename "$d" | sed 's/^es-theme-//')")
        done
    fi
    N=0
    for t in "${THEMES[@]}"; do
        src="$HERE/assets/es-theme-$t"
        [ -d "$src" ] || { echo "跳过 $t：包内没有这个主题"; continue; }
        [ -d "$B/es-theme-$t" ] || { echo "跳过 $t：设备上没有安装该主题"; continue; }
        echo "安装素材 $t ..."
        cp -r "$src/." "$B/es-theme-$t/"
        (cd "$src" && find . -type f) | while IFS= read -r f; do
            chmod 777 "$B/es-theme-$t/$f"
        done
        N=$((N+1))
    done
    [ "$N" -gt 0 ] || echo "素材：设备上没有匹配的 es-theme-*，未安装"
fi

# ---- 4. 核心检测（只提示，不阻断）----
CORE="$COREDIR/makecode_arcade_libretro.so"
if [ -n "$COREDIR" ] && [ ! -f "$CORE" ]; then
    echo
    echo "提醒：未检测到 RetroArch 核心 $CORE"
    echo "      没有核心只能看到菜单入口，进游戏会黑屏。请从项目 Releases 下载核心包，"
    echo "      把 makecode_arcade_libretro.so 放进 $COREDIR/"
elif [ -z "$COREDIR" ]; then
    echo "提醒：未找到 RetroArch cores 目录，核心需自行安装。"
fi

# ---- 5. 重启 ES ----
if command -v systemctl >/dev/null 2>&1 && systemctl restart emulationstation 2>/dev/null; then
    echo "ES 已通过 systemctl 重启"
elif [ -x /etc/init.d/S31emulationstation ]; then
    /etc/init.d/S31emulationstation restart
    echo "ES 已通过 init.d 重启"
elif command -v emulationstation >/dev/null 2>&1; then
    killall emulationstation 2>/dev/null || true
    sleep 1
    emulationstation >/dev/null 2>&1 &
    echo "ES 已手动重启"
else
    echo "请手动重启 EmulationStation（重启掌机也可以）"
fi

echo "完成。"
