# 真机台账（DEVICE-LEDGER）

> 一眼看清有哪些设备、跑什么版本、怎么连。
> 验收过程见 `DEVICE-TEST.md`，性能数据见 `perf-2026-11-04/`，兼容性细节见 `ANDROID-2026-11-08.md`。
>
> **更新规则**：发版后用 `out/therm/softinfo.sh` 重采一遍，或手工改「核心」列；
> 设备新增/退役就加删行，别让表滞后于现实。

## 1. Linux 掌机（11 台）

| 别名 | IP | 型号 | SoC / 内存 | 系统 / 内核 | RA | 核心 | 状态 |
|---|---|---|---|---|---|---|---|
| `cubexx` | <PRIVATE_IP> | Anbernic RG CubeXX（H700，标识 `rgcubexx-h`） | 4×A55 1.80G / 973MB | muOS 2606.0 (ANDROMEDA) / 4.9.170 | 1.22.2 | **0.3.10** | 在线 |
| `rgb30c` | <PRIVATE_IP> | Powkiddy RGB30 | RK3566 1.99G / 967MB | Debian 13 (trixie) / 5.10.226 | 1.22.2 | **0.3.10** | 在线 |
| `rg353m` | <PRIVATE_IP> | Anbernic RG353M | RK3566 1.99G / **1971MB** | Debian 13 / 5.10.226 | 1.22.2 | 0.3.3 | 关机 |
| `rg353v` | <PRIVATE_IP> | Anbernic RG353V/VS | RK3566 1.99G / 967MB | Debian 13 / 5.10.226 | 1.22.2 | 0.3.3 | 关机 |
| `rk2023` | <PRIVATE_IP> | Powkiddy RK2023 | RK3566 1.99G / 964MB | **Ubuntu 19.10** / 4.19.172（glibc 2.30） | **1.19.1** | 0.3.3 | 关机 |
| `rgb30a` | <PRIVATE_IP> | Powkiddy RGB30 | RK3566 1.99G / 967MB | Debian 13 / 5.10.226 | 1.22.2 | 0.3.3 | 关机 |
| `rgb30b` | <PRIVATE_IP> | Powkiddy RGB30 | RK3566 1.99G / 967MB | Debian 13 / 5.10.226 | 1.22.2 | 0.3.3 | 关机 |
| `r36sclonea` | <PRIVATE_IP> | R36S Clone Type2（RG351MP 壳，host 实测 `r36s-clone-b`，镜像预置与别名无关） | RK3326 1.30G / 918MB | Debian 13 / **4.4.189** | 1.22.2 | 0.3.3 | 关机（12-05 短暂在线验证过 es_theme_assets 主题安装路径，此前已有 makecode 部署） |
| `r36scloneb` | <PRIVATE_IP>（原，现被 K36 占用） | R36S Clone Type2（RG351MP 壳，host `r36s-clone-b`） | RK3326 1.30G / 918MB | Debian 13 / **4.4.189** | 1.22.2 | 0.3.3 | **离线：USB 网卡被新机 K36 拿走** |
| `k36` | **<PRIVATE_IP>**（2026-11-28 换址，原 .137） | Kinhank K36（hostname/DTB 均为 `k36`/`Kinhank K36`，RK3326 克隆家族；2026-11-27 上线；**红色外壳**，用户口中的"红色机器"） | RK3326 1.30G / 918MB | Debian 13 / **4.4.189** | 1.22.2 | **0.3.12** | 在线 |
| `r36max` | **<PRIVATE_IP>**（2026-12-22 上线，承接原 `r36s` 的 .79；别名 `r36s` 同指此机） | XiFan R36Max（hostname `r36max`，替换初代 R36S） | RK3326 1.30G / 918MB | Debian 13（ArkOS 镜像） / **4.4.189** | 1.22.2 | **0.3.12** | 12-22 部署完成（66 张卡带、5 套 ES 主题；gl 正常；WiFi+SSH 时喇叭有电流声，属 USB RTL8188EU 射频耦合，见下文）；12-23/12-26 离线待复核 |

系统分布：Debian 13 ×11（本表 10 + §2 的原 `r36s`）/ ArkOS ×1（rk2023，实为 Ubuntu 19.10 底）/ muOS ×1。
卡带目录：Debian/ArkOS=`/roms/makecode`、muOS=`/mnt/mmc/ROMS/MakeCode Arcade`。

## 2. 其他平台

| 别名 | IP | 设备 | 规格 | 系统 | 核心 | 状态 |
|---|---|---|---|---|---|---|
| （Lakka） | <PRIVATE_IP> | Nintendo Switch OLED（Mariko） | 6 核 2.295G / 3.9GB | Lakka / L4T 4.9.140 | 0.3.3 `lakka-arm64` | 关机 |
| `r36s`（原） | **<PRIVATE_IP>**（曾为 .81 → .78，DHCP 再换址；2026-11-28 实测） | 初代 R36S（hostname `clone-r36s`，DTB 同为 `R36S Clone Type2`） | RK3326 1.30G | Debian 13 | **0.3.10** | 关机（12-05 下线；**后续掌机测试用 k36 代替，系统同为 Debian 13**） |

- Switch 另有独立的 `nx-v*` 线（Horizon 静态库 + NRO），挂起等上游，产物同为 0.3.3。
- Lakka 的核心在 `/storage/cores/`，卡带在 `/flash/roms/pxt64_collections/`（20 张）。
- R36S（原）2026-11-12 维修回归：实机 `strings` 显示此前为 **0.3.2**（台账误记 0.3.3），已升 **0.3.9**；golden 三例末帧哈希与 x86_64 基线逐位一致（0556e78f / e82844f7 / 0eb7884c），3 张 PATCH 夹具（crash-scale / crash-idiv / oversize-section）全过，其中 oversize-section 为预期 `load_game -> FAIL`（VM error 1014）。
  2026-11-19 起 DHCP 换址到 **.78**（原 .81 已不可达），同日升 **0.3.10**；它的 hostname 是
  `clone-r36s`、DTB 也叫 `R36S Clone Type2`，**别据此判成 clone 机**——初代 R36S 刷的就是这套镜像。

## 3. Android 设备（7 台，含 2 台电视盒子）

| 别名 | adb id | 设备 | 系统 | 屏幕 | 核心 | 用途 |
|---|---|---|---|---|---|---|
| G Cloud | `<DEVICE_ID>` | 罗技 G Cloud `GR0006` | Android 11 / SDK 30 | 1080×1920 @320 | 0.3.5 | 无 root，RA 里能跑；shell 宿主必 906 |
| `rtwo` | `<DEVICE_ID>` | Motorola XT2301-5（骁龙 8 Gen 2） | **Android 16 / SDK 36** | — | 0.3.5 | RA 1.21.0 是 `targetSdk=28` 才跑得起来 |
| `oxygen` | `<DEVICE_ID>` | Xiaomi Mi Max 2（骁龙 625） | **Android 7.1.1 / SDK 25** | — | **0.3.10**（shell 宿主） | **常规长测机**：3.7GB / data 43GB；RA 内核心未动。WiFi **<PRIVATE_IP>**（2026-12-03 实测） |
| `hydrogen` | `<DEVICE_ID>` | Xiaomi Mi Max（一代，骁龙 650） | **Android 7.0 / SDK 24** | — | **0.3.10**（shell 宿主） | 21/21 一致（SDK<30 无 TBI）。WiFi **<PRIVATE_IP>**（2026-12-03 实测） |
| `78p01` | `<DEVICE_ID>` | 78Dian 78P01（MT6592，8×A7 1.14G / 2GB） | **Android 4.2.2 / SDK 17** | 720×1280 | 0.3.10 armv7（垫片） | **唯一纯 32 位系统** + 最低端性能样本；21/21 逐位一致。WiFi **<PRIVATE_IP>**（2026-11-28 实测，MAC `<MAC>`；与关机的 `rgb30a` 同址，DHCP 回收复用） |
| `persee` | `<DEVICE_ID>` | Orbbec Persee 电视盒子（RK3288，4×A17 / 2GB） | **Android 5.1.1 / SDK 22**（userdebug，可 adb root） | 1920×1080 | **0.3.10 armv7（免垫片）** | **低端电视盒样本**：SDK 22 直接 dlopen 成功，证明 78P01 的缺符号是 SDK 17 特有；RA32 1.22.2 已装、Intent 直启跑卡带正常。WiFi **<PRIVATE_IP>**（2026-12-03 实测） |
| H96 Max M2 | `<PRIVATE_IP>:5555`（网络 adb） | 宇视/ RockChip `XY3528`（RK3528，`rk3528_box`）电视盒子 | **Android 13 / SDK 33**（有 root） | 1920×1080 | **0.3.11 arm64**（RA 内） | 2026-12-03 新上线并一条龙部署：RA 1.22.2 aarch64（NAS `apps/apk/RetroArch_aarch64.apk`）、core 装进 app 内部目录、64 卡带在 `/sdcard/roms/makecode`、Pong 出画正常。**坑：必须 `pm grant` READ/WRITE_EXTERNAL_STORAGE，否则卡带不可见黑屏** |
| H96 Max M2 #2 | `<PRIVATE_IP>:5555`（网络 adb） | 宇视/ RockChip `XY3528`（RK3528）电视盒子，serial `<DEVICE_ID>`（.127 那台是 …<ID_TAIL>） | **Android 13 / SDK 33**（有 root） | 1920×1080 | **0.3.11 arm64**（RA 内） | 2026-12-03 同款第二台，一条龙同流程部署（RA 1.22.2 + 私有目录核心 + 64 卡带 + `pm grant`），Pong 出画正常 |

合计 **20 台**：11 台 Linux 掌机（§1 的 10 台 + §2 的原 `r36s`）+ 1 台 Switch(Lakka) + 8 台 Android（含 3 台电视盒子）。

2026-11-19 部署 0.3.10（linux-arm64 md5 `005a7c49ffa27139813f54365bd73387`，733 880 B）：
- **rgb30c / cubexx / r36s（原 .78）** 三台升级，golden 三例与基线逐位一致
  （0556e78f / e82844f7 / 0eb7884c），`--reinit=2` 三轮 `SET_PIXEL_FORMAT` 协商 6 次、
  末帧哈希不变 —— PATCH 20（重载重协商）真机生效。
- **persee（RK3288 电视盒子，新入库）**：0.3.10 android-armv7（md5 `0575ef6cf5d381715e6968729363b18c`）
  **无需垫片**直接 dlopen（SDK 22 bionic 已有 log2/strtold 等符号），21 卡 ×600 帧
  **21/21 与 android21 基线逐位一致**；12000 帧吞吐 ping ~3000 / Blocky ~2000 /
  cube-land ~214 fps（约为 78P01 的 2~6 倍）。装 RA32 1.22.2 后 Load Core 列表出现
  「MakeCode Arcade (unofficial)」，Intent 带 ROM/LIBRETRO extra 直启 Pong 正常出画。
- r36s（原 .78）/ rgb30c 核心目录的历史 `.bak` 已移出（铁律：.bak 留在核心目录会被前端
  glob 成重复条目）。

2026-11-09 用 0.3.7 的 `android-arm64` 核心（md5 `8e3e37c383cd290a72cf34f901aa5935`，
455 136 B）在 Mi Max 2 上跑 21 张卡带 ×600 帧：**21/21 与桌面 x86_64 基线逐位一致**，
单个卡带 0–3 s。这条链路是改核心后的首选快速回归，G Cloud / Moto 那两台仍停在 0.3.5。

> 0.3.8 的 `android-arm64`（md5 `ed2a6a56f0e1a1ef410541892ba7dca7`，455 136 B）：体积与
> 0.3.7 相同，但补上了 `DF_1_NODELETE`（0.3.7 的 Android 包一直缺这个标志），md5 因此不同。
> 2026-11-10 用它在 Mi Max 2 上跑 21 卡 ×600 帧：**21/21 与桌面基线逐位一致**。
>
> 0.3.9 的 `android-arm64`（md5 `9ad8e8d763d3c003b3a3a7fb127b7e5b`，456 136 B）：
> PATCH 13/14/15 后体积 +1 000 B。2026-11-10 晚在 Mi Max 2 上跑 21 卡 ×600 帧：
> **21/21 与桌面 x86_64 基线逐位一致**（`run_shellhost.sh` 结论「全部一致」、exit=0）。
> 注意 Android 上跑的是 shell 宿主、不动 RA 里的核心，所以这里验的是发行包里的 `.so`。
>
> 2026-11-14 在小米 Mi Max 一代（SDK 24，`hydrogen`/`<DEVICE_ID>`，shell 域）上同一套 21 卡 ×600 帧：
> **21/21 与桌面 x86_64 基线逐位一致**（`run_shellhost.sh` 结论「全部一致」、exit=0）。
> 证明 0.3.9 在更老的 SDK 24 上也等价，TBI/906 未触发（SDK<30 预期内），可作第二台 Android 回归机。
>
> **78P01（2026-11-19）**：纯 32 位系统（主 ABI 就是 `armeabi-v7a`，不是 arm64 兼容模式），
> MT6592 八核 A7 但默认只有 2 核在线、1.14GHz，Android 4.2.2 / SDK 17，已装 `com.retroarch.ra32`。
> 发版 armv7 核心（API 21 编译）在这里 `dlopen` 直接失败——老 bionic 缺 9 个符号
> （`log2`/`strtold`/`wcstof`/`wcstoll`/`android_set_abort_message`/`dl_unwind_find_exidx` 等）。
> 用 `tools/android_test/api17_shim.c` 编出 `LD_PRELOAD` 垫片补齐后，0.3.10 armv7 核心
> **21 卡 ×600 帧 21/21 与 android21 基线逐位一致，全部 rc=0**；
> 2400 帧墙钟吞吐 ping ≥1200 / Blocky ~343 / cube-land ~104 fps（2 核 A7、秒级精度）。
> 这台补上了 32 位验收此前只在 SDK 24/25 的 arm64 机上做过的空白，也是最低端性能样本。
> 垫片只是测试脚手架，不进发布物；玩家用 RA32 装核心不受影响（RetroArch 自带这些符号）。
>
> **persee（2026-11-19，新增）**：RK3288 电视盒子，Android 5.1.1 / SDK 22，纯 armv7，
> `adb root` 可用。0.3.10 armv7 核心**免垫片**直接 dlopen（SDK 22 的 bionic 已有 `log2`/
> `strtold` 等）——反证 78P01 的缺口是 SDK 17 特有。21 卡 ×600 帧 21/21 逐位一致；
> 装 RA32 1.22.2 后 Load Core 出现「MakeCode Arcade (unofficial)」，Intent 直启跑卡带正常出画。
> 该机 `/data` 的 `df` 报 3.1 GB 空闲但写文件必 `ENOSPC`（疑似分区实际尺寸小于文件系统记录），
> 只能 `adb push` 到 `/sdcard` 再由设备端起进程读，`/data/local/tmp` 不可再新建文件。
>
> **0.3.10 全设备复核（2026-11-19 22:10）**：在线 7 台全部跑在 0.3.10 上且回归全过——
> Linux 三台（cubexx/rgb30c/r36s）golden 三例 + `--reinit=2` + 三张夹具；Android 四台
> （oxygen/hydrogen 21 卡、78p01 21 卡 + 垫片、persee 21 卡 + 真 RA）。
> **跨位宽实测：32 位（persee armv7）与 64 位（oxygen arm64、Linux arm64）跑
> `ping.pxt64` 300 帧的末帧哈希完全相同（`0556e78f…`）**，即 0.3.10 release notes 里
> 「32 位与 64 位末帧哈希本来就不相同」的说法不成立（该句源自 32 位包首测时的时序差异判读），
> 待 0.3.11 更正。跨位宽可比反而是好事：一套 golden 基线就能同时守住两套指针布局。

## 4. 版本登记（linux-arm64 核心）

| 版本 | 核心 MD5 | 大小 | 备注 |
|---|---|---|---|
| 0.3.12 | linux-arm64 `65e51a076674e691d9e9736d292d38a1` / 734 504 B | — | **本地 4 端口多人正式发版**：4 RetroPad → `controller.player1`–`player4`（keycode 分段 +7×N；START/SELECT 仅 port0）；默认仅 port0 启用 JOYPAD。单人末帧哈希 3 条与 0.3.11 逐位不变，新增 4 条多人 golden，合计 **7/7**；全端口按键矩阵后 golden 扩至 **72 条**。资产 14 主包 + 3 平台包 = 17，tag `core-v0.3.12`；k36 与 r36max 均已部署 |
| 0.3.11 | linux-arm64 `83befb0d19aa99b2f77b23554242abea` / 733 880 B<br>android-arm64 `e69c817a8f9db59e420818d90037e226` / 456 688 B | — | **零行为变化**（二进制仅版本号字符串不同）：命名统一 `makecode_arcade_libretro`、macOS x64/arm64 首次进 Release、12 主包。CIA banner 点阵字模补全（修 `3` 歪斜 + `O` 缺字）——首版 Release 因图标问题撤版重发，现行 tag 指向 `5ad275f`。golden 三例本地逐位一致；新 tag run `44731664054` 全绿、20 资产齐全 |
| 0.3.10 | linux-arm64 `005a7c49ffa27139813f54365bd73387` / 733 880 B<br>android-armv7 `0575ef6cf5d381715e6968729363b18c` / 712 940 B | — | **PATCH 20**（重载重协商，修 Vita 偏色）等 5 条真机缺陷；32 位包落地（含 android-armv7）。2026-11-19 已铺 3 台 Linux 掌机 + 电视盒子（免垫片 21/21），详见上方部署记录 |
| 0.3.9 | `2cb2236308791b49eb96b08202502d33` | 733 432 B | **PATCH 13/14/15**：两处整数除零不再带崩宿主；镜像段校验失败 `load_game` 返回 false 并打 `VM error 1014`。两台 Linux 掌机 golden 三例与 0.3.8 逐位一致 + 3 张回归夹具全过，真 RA 退出码 0 |
| 0.3.8 | `eb4eb21716d77ecaabd77357b5ce1ea7` | 732 496 B | **首个 strip 版本**（原 5.0 MB）+ 独立 `-debuginfo.zip`；补 Android/musl 的 `DF_1_NODELETE`。qemu 跑 golden 三例与 0.3.7 逐位一致 |
| 0.3.7 | `a3e8b64dc602fc98de331a7a1c1dc003` | 5 007 984 B | 修 PATCH 11/12 + 退出 139（`DF_1_NODELETE`）；两机实测退出码 0 |
| 0.3.6 | — | — | 零行为变化（工程债），未在真机铺开 |
| 0.3.5 | `5e8e2b51bc1b055e4d6c1266a9f9fb90` | 5 008 656 B | libretro 契约修复 + 移除 PNG 解码 |
| 0.3.4 | `7bd2bfe0392c44fec0593107e039e157` | 5 170 520 B | — |
| 0.3.3 | `9da97c82daa676fe93bb4d61634f7dbf` | — | 7 台关机机 + Switch Lakka 仍在此版 |

## 5. 容易忽略的差异（踩过的坑）

**目录与命名**
- **`.info` 位置**：只有 muOS 把核心与 `.info` 分开放（核心 `/opt/muos/share/core`，
  `.info` `/opt/muos/share/emulator/retroarch/info/`），换核心极易漏改。其余系统两者同目录。
- **Android 的 `.info` 主文件名必须与 `.so` 完全一致**，放在 RA 的「核心信息」目录；
  换完要删同目录 `core_info.cache`，否则前端仍显示旧版本。该缓存是 8 字节 `#RZIPv1#` 头
  + zlib 压缩 JSON，可用 `zlib.decompress` 解开核对。
- 换核心后 `.bak` 必须移出核心目录，否则被前端 glob 成重复条目。

**常开情况（2026-11-19 晚实测；下方为当日快照）**
- 2026-12-26 复核：`k36` 在线（0.3.12、`gl`）；`r36max` 自 12-22 晚起 intermittent 离线（12-23/12-26 多次 SSH 超时），上线后需补跑 72 条 golden。
- `r36max` WiFi 噪音：内置 `wlan0` 为 USB RTL8188EU（`0bda:0179`，驱动 `8188eu`），SSH/数据传输时喇叭出现滋滋/哒哒声，属 2.4G 射频与未屏蔽音频功放耦合的硬件限制，无害；缓解用耳机、游戏时关 WiFi、OTG 延长线把网卡挪远或 USB 有线网，软件 `rtw_power_mgnt=0` 效果不稳定。
- Linux 掌机在线：`cubexx`（.149）、`rgb30c`（.101）、`r36s`（原，**现为 .78**；
  原 .81 已不可达，hostname `clone-r36s` 是镜像默认值，不代表是 clone 机）。
- 网段另有 `.88` 与 `.196`，均非测试设备：`.88` 是**路由器**（OpenWrt 默认 dropbear +
  仅 ssh-rsa，banner 看着像老掌机，别去连；它的出现与 DHCP 租约过期的地址冲突是同一回事），
  `.196` 是**小 NAS**（Ubuntu OpenSSH 8.9）。
- Android 侧当前 USB 在线：`oxygen`、`hydrogen`、`78p01`、`persee`（新）。
- 其余设备关机或送修，要动先请用户开机。
- 2026-11-10 08:24~19:23 `cubexx`（.149）短暂关机：无 ARP、22 端口超时，同网段扫 22 端口只剩
  .1（路由）/ .69（工具机）/ .84（另一台 dropbear，root 密码不对，不是 cubexx）/
  .101（rgb30c）/ .196 —— **判设备关机或掉网，不是改 IP**。19:23 开机后已补升 0.3.8 并实测通过。

**账号与登录**
- `rgb30c` 的 SSH 用户是 **`ark`**（root 公钥未装，sudo 免密）；其余 Linux 掌机多用 `ark`。
- 换系统后 host key 变了 → 先 `ssh-keygen -R <ip>`，否则 `Host key verification failed`。
- R36S Clone 恢复镜像后 `/home/ark` 是 777，sshd `StrictModes` 拒公钥 → `chmod 755 ~`。
- 全新镜像默认 ssh disabled、家目录 700、`fluidsynth`/`mpris-proxy` 全局自启。

- Switch/Lakka 只开密码认证（root/root），Windows 下需要原生 askpass exe（`zig cc` 编 20 行
  C 程序打印 `$ASKPASS_PW`），cmd 脚本会静默失败。

**EmulationStation 主题/图标**

> 素材已入库 `tools/es_theme_assets/`（含生成脚本、安装脚本、各主题取图规则与踩坑），设备部署用 `bash tools/es_theme_assets/install.sh <host> [theme ...]`。普通玩家分发用 [es-themes-v1](https://github.com/whmzsu/makecode-arcade-libretro/releases/tag/es-themes-v1) 的 `mca-es-themes-v1.zip`（`package_user.py` 生成，2026-12-26 已发布为独立 Release）：设备本地 `bash install.sh` 依次补 es_systems.cfg makecode 入口（模板 `es_systems_makecode.xml`，备份 `.bak-mca`）→ 建 `/roms/makecode` → 补已装主题素材 → 检测 RA 核心 → 重启 ES；2026-12-05 在 r36s 实测全通，2026-12-22 在 r36max 补装 5 套主题全通。
- 当前主题（2026-12-05 核实）：`rgb30c` = **`es-theme-replica`**（用户反复切主题试素材，已不是 sagabox）；`r36s` / `k36` = `es-theme-nes-box`；`r36max`（2026-12-22 上线）= `es-theme-nes-box`，5 套已装主题均已补 makecode 素材。12-03 把 makecode 图标只加进 nes-box，所以 rgb30c 一开始看不到。
- sagabox 按系统取图只有两个路径：`_art/logos/${system.theme}.png`（图标）与 `_art/characters/${system.theme}.png`（系统页大图/背景，1080×1080 透明底），系统目录只放文字描述。2026-12-05 已补 `_art/logos/makecode.png`（复用 nes-box 的 1000×287 `system.png`）、`_art/characters/makecode.png`（本地生成的透明底紫色 MakeCode 横幅，带柔和阴影）与 `makecode/theme.xml`，`sudo systemctl restart emulationstation` 后生效，用户确认 OK。
- 同日把 rgb30c 上装的 **8 套主题全部补齐**：freeplay `makecode/{system.png,buttons.svg}`；replica `logos/makecode.svg`（**纯 path SVG**：potrace 灰字 `#c6c7c6` + 官方四色方块图标；ES 渲染器不支持 `<image>`，base64 内嵌 PNG 会让整个 system view 空白）；simply-basic `_art/logos/makecode.png`；sagamodern `_art/logos/{color,white}/makecode.jpg` + 四套比例背景 `_art/backgrounds*/makecode.jpg`；saganx `_art/art/makecode.jpg`；switch `_art/artwork/makecode.jpg`；加 nes-box / sagabox。各主题的系统目录补 `makecode/theme.xml` 文字描述（freeplay/replica 无此目录）。换主题后重启 ES 即可。sagamodern 的 `_art/backgrounds{30,32,43}/` 三种比例**不能用同一张 853×480**（应为 480×480 / 480×320 / 640×480），且首版深蓝渐变（亮度 ~20）看起来像空白；2026-12-05 已重做明亮像素风（天蓝+草地+彩色方块）并按正确尺寸落位；white logo 需把紫底抠透明只留白字+彩条，否则整块染白。
- `r36s` / `k36`（ArkOS，各 5 套主题）2026-12-05 补了 nes-box 之外的 4 套：freeplay `makecode/{system.png,buttons.svg}`、replica `logos/makecode.svg`（同上纯 path 版）、switch `_art/artwork/makecode.jpg` + `makecode/theme.xml`、minimal-arkos `art/makecode.png`（1000×287，`art/${system.theme}.png`）。安装脚本 `.workbuddy/tmp/mca-icons/install-arkos.sh`，两台 ES 已重启。cubexx 是 muOS，走自己的主题体系，不适用 ES `es-theme-*`。

**部署操作（cubexx 是 BusyBox）**
- 无 `tar -z` → 用 `gzip -dc x.tgz | tar x -C dir` 或**直接 `scp` 传文件**（2026-11-10 补升
  0.3.8 用的是 scp，最省事）；无 `stat` → 用 `wc -c`；无 `install` → 用 `cp` + `chmod`。
- 掌机 **`/tmp` 是 noexec**，可执行文件要放家目录。
- `ssh host 'bash -s' -- args` 里带空格的路径会被拆开 → 用 glob 或写死在脚本内。

**环境特性**
- 待机 `powersave` 288MHz，吞吐虚低约 6 倍；测性能前切 `performance`，测完复原。
- RK3566 的 DDR 常驻 324MHz，`echo performance > /sys/class/devfreq/dmc/governor`
  可再涨 7~14%（RK3326 只有 2~3%，重启不保留）。
- `rk2023` 是唯一非 Debian 13 的 Linux 机（Ubuntu 19.10 / glibc 2.30 / RA 1.19.1），
  兼容性上最像「外来户」，新特性优先在它上面试。
- **R36S Clone 的 DTB 必须**是 `rk3326-r36s-type2-panel1-with-amp-linux.dtb`，
  否则喇叭无声、耳机正常。

**Android**
- adb 在 `$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe`（不在 PATH）；Git Bash 里
  必须 `export MSYS_NO_PATHCONV=1`，否则远端路径被改写成 Windows 路径。
- `adb push` 覆盖已有文件会掉执行位，之后要 `chmod 755`。
- 核心目录在私有区（`/data/user/0/com.retroarch.aarch64/cores/`）无 root 写不进，
  只能走 RA 的「Install or Restore a Core」。
- **SDK < 30 才有逐位可比的哈希**：Mi Max 2（SDK 25）shell 宿主与桌面一致；
  SDK ≥ 30 的 shell 域进程必撞 TBI（top byte `0xb4`），pxt NaN-boxing 的 `isDouble`
  全误判 → `PANIC 906`，那种设备只能走 RA 或 `targetSdk=28` 的测试 APK。

## 6. 判「问题与核心无关」的门槛

必须做**同配置只换核心**的版本对照，不能只看日志停在哪。
0.3.3~0.3.5 曾在两台 muOS/Debian 机上被误判成「RA 固有 139」，
直到拿 0.3.5 与 0.3.7 对照才定位到核心侧的 static 析构 + `dlclose`
（详见 `DEVICE-TEST.md` 末节与 `MEMORY-lessons.md`）。
