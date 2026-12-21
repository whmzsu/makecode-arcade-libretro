# MakeCode Arcade core v0.3.11

## 一句话：统一命名 + macOS 正式进发版矩阵，画面一位没变

这一版是**发版形态**版本，没有行为改动：正常卡带的末帧哈希与 0.3.10
**逐位相同**（golden 三例 `0556e78f` / `e82844f7` / `0eb7884c`）。

## 1. 资产：14 主包（macOS 首次进 Release）+ 3 平台 zip = 17 个

| 组 | 内容 |
|---|---|
| 64 位（9） | `windows-x64` `windows-arm64` `linux-x64` `linux-arm64` `macos-x64` `macos-arm64` `android-arm64` `android-x86_64` `lakka-arm64` |
| 32 位（5） | `windows-x86` `linux-x86` `linux-armhf` `android-armv7` `android-x86` |
| 平台资产（3） | `makecode_arcade_ctr.zip`（3DS）/ `makecode_arcade_vita.zip`（Vita）/ `makecode_arcade_switch.zip`（Switch） |

> **2026-12-17 补发**：`android-x86` / `android-x86_64` 两个包在 v0.3.11 发布后
> 追加到本 Release（版本号与卡带格式不变，未升版本、未改 tag）。两者给
> **Android 模拟器**用，真机 ARM 设备仍选 `android-arm64` / `android-armv7`；
> 均在 32/64 位 AVD 上跑过 golden 逐位一致，与 buildbot 四 ABI 覆盖对齐。
>
> **2026-12-19**：未 strip 符号包不再随 Release 发布，只留构建侧 CI artifact
> （`release-symbols`，含 build-id 配对），玩家无需下载；排查需找维护者。
>
> **2026-12-21：本地多人支持（行为改动，已在 v0.3.12 发版）**。core 支持 4 个
> RetroPad 端口 → MakeCode `controller.player1`~`player4`，同屏最多 4 人（需卡带
> 本身写了多人逻辑）。端口 N 的按键按官方 keycode 分段（+7×N）注入，系统键
> START/SELECT 只绑端口 0。单人末帧哈希 3/3 逐位不变；新增 4 条多人回归（端口
> 0-3 的 A 分别驱动四个玩家）。**本次改动在 v0.3.11 tag 之后，用法见 v0.3.12
> release notes**。

**macOS（`macos-x64` / `macos-arm64`）首次随 Release 发布**，且不是"编过就算"：
两个包都在 GitHub 真实 macOS runner 上 dlopen 实跑——golden 三例末帧哈希与
Linux 逐位一致、`--reinit=2` 三轮重载协商正常、`SET_PIXEL_FORMAT` 次数符合预期。

## 2. 3DS / Vita / Switch 核心文件统一命名

自本版起，平台 zip 内的核心文件从旧短名 `mca_libretro.*` 统一为
`makecode_arcade_libretro.*`（`.cia` / `.self` / `.nro` / `.info` 同步更名）。
功能无变化，但**老用户必须先装新版、再删旧文件**（顺序反了 RetroArch 会因
记录的上次核心路径缺失而打不开）：

- **Vita**：装新 `ux0:/data/retroarch/cores/` 后，删除旧 `mca_libretro.self`
  与 `mca_libretro.info`，否则 Load Core 出现重复项；若上次用的就是旧核心导致
  RA 卡死，删 `ux0:/data/retroarch/config/MakeCode Arcade/` 后重启即恢复
- **3DS**：按标题 ID 覆盖安装即可，旧的 `.cia` 建议删除

详见下方「资产怎么选」中的更名说明。

## 3. 更正 v0.3.10 的一处说法

0.3.10 说明里写过「32 位与 64 位的末帧哈希本来就不相同，不跨位宽比对」——
**这个说法不成立**，源于当时对首测时序差异的误判。真机实测：32 位设备
（android-armv7）与 64 位设备（android-arm64 / linux-arm64）跑同一张卡带
300 帧，末帧哈希完全相同。跨位宽可比反而是好事：**一套 golden 基线就能同时
守住两套指针布局**，32 位回归不再需要独立基线。

## 4. 官方收录（buildbot）准备

仓库侧为提交 libretro 官方收录做的工程准备全部落地：

- macOS 两条收录 job（真实 runner 双架构验证，转硬断言）
- 3DS / Vita 静态收录 job
- 5 个桌面 job 显式注入 platform（修正同 runner 连续编译的"对象串味假绿"）
- `buildbot-sim`：win-i686 / linux-i686 / linux-aarch64 三条官方矩阵目标在
  GitHub 侧先行模拟（独立 runner + `file` 架构断言）
- `tools/verify_github_assets.py`：核对 Release 上玩家真正下到的 zip

## 5. 核心源码：零行为改动

唯一的源码改动是分段性能计时插桩（`MCA_PROFILE`），**默认关闭、零开销**，
不影响任何发布物。发版包内 19 个补丁全部在位（`tools/check_pxt_patches.py`
校验通过）。
