# EmulationStation 主题素材（MakeCode Arcade）

给 ArkOS / Debian 掌机的 EmulationStation 各主题补 MakeCode Arcade 系统图标与文字。
**不是 RetroArch 核心资产**，只影响前端系统页显示。muOS（cubexx）用自己的主题体系，不适用。

## 目录

```
tools/es_theme_assets/
├── README.md             本文件
├── generate.py           从源图重新生成 assets/（需 Pillow；replica SVG 需 potrace）
└── assets/               按主题分目录，路径与设备上的相对路径一一对应
    ├── es-theme-nes-box/makecode/{system.png,background_icon.png,theme.xml}
    ├── es-theme-freeplay/makecode/{system.png,buttons.svg}
    ├── es-theme-minimal-arkos/art/makecode.png
    ├── es-theme-replica/logos/makecode.svg
    ├── es-theme-sagabox/{_art/logos/makecode.png,_art/characters/makecode.png,makecode/theme.xml}
    ├── es-theme-sagamodern/{_art/logos/{color,white}/makecode.jpg,_art/backgrounds*/makecode.jpg,makecode/theme.xml}
    ├── es-theme-saganx/{_art/art/makecode.jpg,makecode/theme.xml}
    ├── es-theme-simply-basic/{_art/logos/makecode.png,makecode/theme.xml}
    └── es-theme-switch/{_art/artwork/makecode.jpg,makecode/theme.xml}
```

## 源素材

`tools/experimental/firmware-pr/data/mca_icons/system.png`（1000×287 RGBA）：紫色横幅 + 白字 + 六色彩条。
`background_icon.png` 同目录。`generate.py` 只依赖这两张 + 硬编码的官方四色方块颜色。

## 各主题取图规则（设备实测，2026-12-05）

| 主题 | 图标路径 | 其他 |
|---|---|---|
| nes-box | `makecode/system.png` | `background_icon.png` + `makecode/theme.xml` |
| freeplay | `makecode/system.png` | 同目录 `buttons.svg` 从 `wasm4/` 拷 |
| minimal-arkos | `art/${system.theme}.png`（1000×287） | 无系统目录 |
| replica | `logos/${system.theme}.svg` | **纯 path SVG**，ES 不支持 `<image>` |
| sagabox | `_art/logos/${system.theme}.png` | `_art/characters/${system.theme}.png`（1080×1080 透明底系统页大图）+ 系统目录 theme.xml |
| sagamodern | `_art/logos/{color,white}/${system.theme}.jpg`（450×300） | `_art/backgrounds{30,32,43}/${system.theme}.jpg` 四种比例 + 系统目录 theme.xml |
| saganx | `_art/art/${system.theme}.jpg`（600×600） | 系统目录 theme.xml |
| simply-basic | `_art/logos/${system.theme}.png` | 系统目录 theme.xml |
| switch | `_art/artwork/${system.theme}.jpg`（600×600） | 系统目录 theme.xml；背景是**全局壁纸**，不按系统 |

`${system.theme}` 来自 `es_systems.cfg`；makecode 系统定义里可以没有 `<theme>` 标签，ES 会用系统名 `makecode`。

## 踩过的坑

1. **replica 的 logo 必须是纯 path SVG**。base64 内嵌 PNG 或外部 PNG 引用都让 ES 渲染器失败，整个 system view 空白（连文字一起没了）。用 potrace 把白字转成 path，再改灰色 `#c6c7c6`，前面拼官方四色方块（`generate.py:replica_svg()`）。
2. **sagamodern 的四种背景比例必须各生成对应尺寸**：`backgrounds`=853×480、`backgrounds30`=480×480、`backgrounds32`=480×320、`backgrounds43`=640×480。全塞 853×480 会显示异常。
3. **sagamodern 背景不能太暗**：首版深蓝渐变（亮度 ~20）看着像空白，改成明亮像素风（天蓝 + 草地 + 彩块）。
4. **sagamodern 的 white logo**：紫底要抠透明只留白字 + 彩条，否则整块染白变白板。
5. **switch 的 artwork 是场景插画 + 大标题**（参考 wasm4 的沙漠图），不是小 logo；背景是全局壁纸，别指望按系统配。
6. 所有落地文件权限 `777`（设备主题目录是 world-writable）。

## 用法：两种分发路径

### A. 给普通玩家 — 成品 zip（无需仓库 / rexec）

```bash
python3 tools/es_theme_assets/package_user.py   # 生成 dist/mca-es-themes-v1.zip
```

zip 直接放到 Release 资产里。玩家解压到掌机跑 `bash install.sh`，脚本按序做五件事：
①`es_systems.cfg` 缺 makecode 时补系统入口（模板 `es_systems_makecode.xml`，改前备份 `.bak-mca`；core/roms 路径按设备自动替换）；②建 `/roms/makecode`（无 /roms 用 /roms2）；③给已装的 `es-theme-*` 补素材；④检测 RA 核心并提示；⑤重启 ES。也能 `bash install.sh replica switch` 只装指定主题素材。
包内 `使用说明.txt` 含前置条件（核心 + .pxt64 卡带）与回滚说明。muOS / Android 不适用。
已在 r36s 实测：入口跳过分支、素材安装、ES 重启全通；插入分支在 r36s 用剥除后 cfg 干跑验证通过。

### B. 维护者推送 — 从仓库直接装设备（Git Bash，需 `~/bin/rexec` + scp）

重新生成素材（Windows，Python 3 + Pillow；replica SVG 需 potrace，缺失时保留已入库版本）：
```bash
python3 tools/es_theme_assets/generate.py
```

安装到设备（从仓库根）：
```bash
bash tools/es_theme_assets/install.sh rgb30c                # 自动装设备上存在的所有主题
bash tools/es_theme_assets/install.sh r36s freeplay switch  # 只装指定主题
```

装完 ES 会自动重启。当前已部署：rgb30c（8 套）、r36s / k36（5 套）。详见 `docs/DEVICE-LEDGER.md`「EmulationStation 主题/图标」。
