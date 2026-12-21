# MakeCode Arcade core v0.3.12

## 一句话：本地多人正式进发版——4 个 RetroPad 同屏；单人画面一位没变

v0.3.11 之后唯一的行为改动是**本地多人**：核心现在向前端声明 4 个手柄端口，
端口 N 的按键注入 MakeCode `controller.player(N+1)`。卡带本身写了多人逻辑
（用了 `controller.player2` ~ `player4`）就能同屏最多 4 人；**单人卡带和只接
一个手柄的玩法完全不变**，不需要改任何设置。

## 1. 怎么用

| 步骤 | 操作 |
|---|---|
| 1 | 下载一张**本身支持多人**的卡带（源码里用了 `controller.player1` ~ `player4`） |
| 2 | RetroArch 里 `Quick Menu > Controls > Port 1` ~ `Port 4`，把要用的端口 Device 设为 **Joypad** |
| 3 | 手柄接对应端口；端口 N 的 A/B/十字键 → 玩家 N+1 的同名按键 |

- 按键按 MakeCode 官方 keycode 分段：玩家 1 起 +0，玩家 2 起 +7，玩家 3 起 +14，
  玩家 4 起 +21（`kPlayerKeyStride = 7`），不串键。
- **START / SELECT 只绑端口 0**（游戏内菜单 / 重置），多人时不会被误触。
- 默认只有端口 0 启用 `RETRO_DEVICE_JOYPAD`，其余端口是 `RETRO_DEVICE_NONE`：
  老前端只填端口 0 时**不会把按键发 4 遍**；要用几人就把哪几个端口设成 Joypad。
- 单人卡带、四端口全开也不会多出玩家——卡带没写多人逻辑就是一个人玩。

## 2. 资产：14 主包 + 3 平台包 = 17 个（与 v0.3.11 同口径）

| 组 | 内容 |
|---|---|
| 64 位（9） | `windows-x64` `windows-arm64` `linux-x64` `linux-arm64` `macos-x64` `macos-arm64` `android-arm64` `android-x86_64` `lakka-arm64` |
| 32 位（5） | `windows-x86` `linux-x86` `linux-armhf` `android-armv7` `android-x86` |
| 平台资产（3） | `makecode_arcade_ctr.zip`（3DS）/ `makecode_arcade_vita.zip`（Vita）/ `makecode_arcade_switch.zip`（Switch） |

未 strip 的符号包自 v0.3.11 起不再随 Release 发布，只留 CI artifact
（`release-symbols`，90 天），排查问题找维护者。

## 3. 回归：末帧哈希 7/7 逐位一致

判等价只看 **final-frame hash**，不看 md5 或文件大小。

| 用例 | 末帧 MD5 |
|---|---|
| `ping` 300 帧 无输入 | `0556e78f7ce0e828f2dc922d210dc047` |
| `probe` 120 帧 无输入 | `e82844f7160449d1767aa69afe788800` |
| `probe` 120 帧 按 A | `0eb7884cb40cef0cb549946af3a942ab` |
| `multi_probe` 60 帧 port 0 按 A | `0eb7884cb40cef0cb549946af3a942ab` |
| `multi_probe` 60 帧 port 1 按 A | `aab0c6e8e88d6f9e0e8bb6bbbb0a4619` |
| `multi_probe` 60 帧 port 2 按 A | `4b7aded7d583ca63394a9591fad79543` |
| `multi_probe` 60 帧 port 3 按 A | `6208cdcca7a75f42997ce50d69aca199` |

前三条与 v0.3.11 **逐位相同**——多人改造没有动到单人的任何渲染或输入链路。
后四条分别断言端口 0–3 的 A 驱动对应玩家；任一端口的 keycode 偏移错位都会
让哈希漂移。工具机实跑：无输入白屏、port 0 红、port 1 黄、port 2 绿、
port 3 蓝；GitHub 真实 macOS runner 上双架构的四条多人基线同样逐位一致。

## 4. 升级注意

- **只替换核心即可**，卡带格式仍是 PXT64，不需要重新导出卡带。
- 3DS / Vita / Switch 平台包沿用 v0.3.11 的统一命名 `makecode_arcade_libretro.*`。
  从更早版本升级仍要**先装新、再删旧短名文件**，顺序反了 RetroArch 会因
  上次核心路径缺失而打不开。
- 补丁校验 19/19 在位；发版资产清单由 `tools/release_manifest.py` 硬断言
  （14 主包 + 3 平台包 + 逐包 SHA256 + `.info` 版本）。
