// libretro_core.cpp — MakeCode Arcade libretro core（路线 B）
//
// M3 状态：pxt VM（vendored pxtapp）+ .pxt64 载入 + RetroPad 按键沿 +
//          BGRA→RGB565 输出 + 单声道音频复制成立体声。
// 载入格式：
//   * .pxt64     字节码镜像（tools/png2pxt64.py 离线转换产物）→ 直接启动 VM
//
// **只认 .pxt64**：get_system_info 的 valid_extensions 也只报这一种，前端按
// 扩展名过滤，官方 .png 卡带根本到不了这里（玩家先用 tools/png2pxt64.py 转换）。
// 核心不解码 PNG，也不为 PNG 做任何提示——非 .pxt64 一律在通用镜像校验处失败。
#include "../libretro.h"

#include "platform.h"

#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <string>

#ifdef _WIN32
#include <windows.h>
#endif

// NX（Switch）诊断宏：非 Switch 平台展开成 (void)0，实现见 nx_diag.cpp
#include "nx_diag.h"
// 3DS/Vita 静态链接平台的 GC 堆注入：非目标平台展开成 (void)0
#include "platform_gc_heap.h"
// 分段性能计时（默认关闭、零开销）。见 runtime/pxtapp/mca_profile.h
#include "mca_profile.h"

#ifdef MCA_PROFILE
// 各 TU 共用的累计槽（唯一定义点）。scheduler.cpp 通过 MCA_PF_END 累加
// VM_EXEC / VM_PUBLISH 两段；本文件累加前端四段。
struct McaProfSlot g_mca_prof[MCA_PF_N];
static unsigned g_prof_reports = 0;
static void mca_prof_do_report(void) {
    static const char* kNames[MCA_PF_N] = {
        "FRONT_TOTAL", "PULL_SCREEN", "PIXEL_CONV", "AUDIO",
        "VIDEO", "VM_EXEC", "DRAW_IMAGE", "VM_PUBLISH"
    };
    fprintf(stderr, "[MCA-PROF] report#%u  stage            us/call  calls\n", ++g_prof_reports);
    for (int i = 0; i < MCA_PF_N; ++i) {
        const McaProfSlot& s = g_mca_prof[i];
        const double us = s.calls ? (double)s.ns / (double)s.calls / 1000.0 : 0.0;
        fprintf(stderr, "[MCA-PROF]           %-14s %8.1f  %llu\n",
                kNames[i], us, (unsigned long long)s.calls);
    }
    // PULL_SCREEN 主要是等 VM 产帧：它 + VM_EXEC 是判断瓶颈在前端还是 VM 的关键
    const double pull = g_mca_prof[MCA_PF_PULL_SCREEN].calls
        ? (double)g_mca_prof[MCA_PF_PULL_SCREEN].ns / g_mca_prof[MCA_PF_PULL_SCREEN].calls / 1000.0 : 0.0;
    const double exec = g_mca_prof[MCA_PF_VM_EXEC].calls
        ? (double)g_mca_prof[MCA_PF_VM_EXEC].ns / g_mca_prof[MCA_PF_VM_EXEC].calls / 1000.0 : 0.0;
    fprintf(stderr, "[MCA-PROF] PULL_SCREEN %.1f us + VM_EXEC %.1f us = %.1f us/frame budget\n",
            pull, exec, pull + exec);
}
#define mca_prof_report mca_prof_do_report
#endif

using namespace mca;

// ---- 崩溃现场 -----------------------------------------------------------
//
// 前端里 core 崩溃通常是"无声退出"：GUI 不显示任何东西，日志缓冲也没 flush。
// 这里挂一个未处理异常过滤器，至少把异常码与故障地址打到 stderr；
// 地址减去模块基址即为 .dll 内偏移，可直接对符号表定位函数。
// （Linux 侧的真机调试走 gdb / coredumpctl，见 docs/M3-VM-HOST.md）
#ifdef _WIN32
static LONG WINAPI mca_unhandled_filter(EXCEPTION_POINTERS* ep) {
    const EXCEPTION_RECORD* er = ep ? ep->ExceptionRecord : nullptr;
    if (er) {
        fprintf(stderr, "[MCA-CRASH] code=0x%08lx addr=%p\n",
                (unsigned long)er->ExceptionCode, er->ExceptionAddress);
        if (er->NumberParameters >= 2) {
            fprintf(stderr, "[MCA-CRASH] info0=%p info1=%p\n",
                    (void*)er->ExceptionInformation[0], (void*)er->ExceptionInformation[1]);
        }
        fflush(stderr);
    }
    return EXCEPTION_EXECUTE_HANDLER;
}
#endif

// ---- 全局（libretro 无 opaque context，用全局状态） ---------------------

static retro_environment_t g_env = nullptr;
static retro_video_refresh_t g_video = nullptr;
static retro_audio_sample_batch_t g_audio_batch = nullptr;
static retro_input_poll_t g_input_poll = nullptr;
static retro_input_state_t g_input_state = nullptr;

static retro_log_printf_t g_log = nullptr;
// 像素格式：RGB565 是本核心的原生格式；前端拒绝时按 libretro 规范退回默认的
// 0RGB1555（坚持按 565 写、前端按 1555 解 → 颜色全错）。g_pixel_format 是
// **实际**要写的格式，渲染路径一律过 out_color()。
static bool g_pixel_format_ok = false;
static enum retro_pixel_format g_pixel_format = RETRO_PIXEL_FORMAT_0RGB1555;
// 版本号只在这里出现一次：.info 打包脚本和运行时横幅都读它
static const char* const kCoreVersion = "0.3.12";

static unsigned g_frame = 0;
static bool g_game_loaded = false;

// ---- 快进 / 慢放 ---------------------------------------------------------
//
// 本核心不做快进 / 慢放（v0.3.0 范围收敛：只做官方模拟器同等的基本功能）。
// RetroArch 的快进 = 前端以更高频率调 retro_run，本核心的画面与音频都是
// 拉动式，取帧越快产出越快；游戏的节拍挂在 VM 虚拟时钟上（forever 循环
// 20ms 一个 tick、pause 等 wakeTime），刻度不变就永远 1x 跑——所以快进
// 只会加快取帧、不会加快游戏时间，慢放由前端降低取帧频率自然得到。

// ---- 输入配置 -----------------------------------------------------------
//
// 按键分三层，各管一段，互不重叠：
//   1. Settings -> Input -> Port 1 Controls：物理键 -> RetroPad 键（前端侧）
//   2. Quick Menu -> Controls：RetroPad 键 -> 游戏功能（我们发的描述符）
//   3. 核心选项：本核心**一个都没有**
//
// 早期版本把"交换 A/B""菜单键是谁""重置键是谁"做成核心选项，结果是同一件事
// 有两个改法、互相打架：改完选项描述符标签跟着变，Controls 页和 Options 页
// 显示的是两套说法（还出现过"两条 Menu、没有 Reset"）。
// 现在一律只走第 2 层：描述符把每个 RetroPad 键的用途写死写清楚，玩家想换键
// 就在 Controls 里把该功能绑到别的物理键 —— 不需要核心选项。
//
// 默认对齐真机掌机：RetroPad A/B = MakeCode A/B（右/下两个动作键），
// 右侧两个小键 START = 游戏内菜单、SELECT = 重置（重新开始）。
// 注意 MakeCode 的 menu 是**游戏内**菜单，与 RetroArch 自己的 "Menu Toggle"
// （呼出前端快速菜单）不是一回事，描述符标签特意用 "Game Menu" 区分。
static constexpr unsigned kMenuMask = 1u << RETRO_DEVICE_ID_JOYPAD_START;
static constexpr unsigned kResetMask = 1u << RETRO_DEVICE_ID_JOYPAD_SELECT;
static bool g_bitmask = false;      // 前端支持 RETRO_DEVICE_ID_JOYPAD_MASK

// 本地多人：MakeCode Arcade 原生支持最多 4 个 controller，键位按玩家分段，
// 每段 7 个 keycode（player1 = 1..7，player2 = 8..14，player3 = 15..21，
// player4 = 22..28；见官方 VM 的 mapKeyCode()）。core 把 RetroPad port N 的
// 按键加 7*N 偏移后发 PXT_INTERNAL_KEY_*，卡带里编译好的 controller.playerN
// 逻辑就会响应 —— runtime 和卡带格式都不用改。
// 系统键（MENU=START / RESET=SELECT）只绑 port 0：菜单是全局的、重启更不能被 P2 误触。
static constexpr unsigned kMaxPlayers = 4;
static constexpr int kPlayerKeyStride = 7;
// 默认只有 port 0 启用（RETRO_DEVICE_NONE = 前端尚未插入手柄）。真实前端在
// 检测到手柄时才调 retro_set_controller_port_device 打开对应端口；这样既不误读
// 未接手柄的空端口，也让只设 port 0 的旧测试宿主行为完全不变。
static unsigned g_port_device[kMaxPlayers] = {
    RETRO_DEVICE_JOYPAD, RETRO_DEVICE_NONE, RETRO_DEVICE_NONE, RETRO_DEVICE_NONE,
};
static bool g_prev_reset_down = false;

// 索引色 → RGB565 调色板（真机 16 色调色板的占位，M2 换成引擎实际调色板）
static uint16_t g_palette[16] = {
    0x0000, 0x002A, 0x5400, 0x542A, 0xA800, 0xA82A, 0xFC00, 0xFC2A,
    0x0015, 0x003F, 0x5415, 0x543F, 0xA815, 0xA83F, 0xFC15, 0xFC3F,
};

// RGB565 → 前端实际接受的格式（只有 565 / 1555 两种，见 g_pixel_format）。
// 所有往 g_fb 写的颜色都过这道转换，像素格式降级时不会再出"红变蓝"。
static inline uint16_t out_color(uint16_t c565) {
    if (g_pixel_format == RETRO_PIXEL_FORMAT_RGB565) return c565;
    const uint16_t r = (uint16_t)((c565 >> 11) & 0x1f);
    const uint16_t g = (uint16_t)(((c565 >> 5) & 0x3f) >> 1);
    const uint16_t b = (uint16_t)(c565 & 0x1f);
    return (uint16_t)((r << 10) | (g << 5) | b);
}

static uint16_t g_fb[kScreenWidth * kScreenHeight];
static int16_t g_audio[2 * 735];      // 立体声交错（音频回调格式）
static int16_t g_audio_mono[735];     // VM 输出为 44.1kHz 单声道 S16
static uint32_t g_bgra[kScreenWidth * kScreenHeight];
static uint32_t g_prev_buttons[kMaxPlayers] = {};
static int g_last_panic = 0;

// ---- panic 显示化 --------------------------------------------------------
//
// VM 崩溃（panic）以前只进 RetroArch 日志，玩家看到的只是"画面冻住"，
// 完全不知道发生了什么。这里在输出帧顶部叠一条横幅（自绘 3x5 像素字体，
// 无外部依赖），把 panic code 直接给玩家：报障时一句话就能对上号。
// 真机掌机屏幕小、玩家也不会接日志，这条比日志有用得多。

namespace {

// 每字符 5 行、每行 3 位（0b111 = 三格全亮），只在横幅里用
uint32_t glyph3x5(char c) {
    switch (c) {
        case 'P': return 0b111101111100100;
        case 'A': return 0b111101111101101;
        case 'N': return 0b101111111101101;
        case 'I': return 0b111010010010111;
        case 'C': return 0b111100100100111;
        case '0': return 0b111101101101111;
        case '1': return 0b010110010010111;
        case '2': return 0b111001111100111;
        case '3': return 0b111001111001111;
        case '4': return 0b101101111001001;
        case '5': return 0b111100111001111;
        case '6': return 0b111100111101111;
        case '7': return 0b111001010010010;
        case '8': return 0b111101111101111;
        case '9': return 0b111101111001111;
        case '-': return 0b000000111000000;
        default:  return 0; // 空格
    }
}

void draw_text_scaled(const char* text, int x, int y, int scale,
                      uint16_t color, int bg_w) {
    for (const char* p = text; *p; ++p) {
        const uint32_t g = glyph3x5(*p);
        for (int row = 0; row < 5; ++row) {
            for (int col = 0; col < 3; ++col) {
                if (!((g >> (14 - row * 3 - col)) & 1)) continue;
                for (int sy = 0; sy < scale; ++sy) {
                    uint16_t* line = g_fb + (y + row * scale + sy) * kScreenWidth;
                    for (int sx = 0; sx < scale; ++sx)
                        line[x + col * scale + sx] = color;
                }
            }
        }
        x += 4 * scale;
        if (x + 3 * scale > bg_w) break; // 防越界（横幅宽度内必然够用，双保险）
    }
}

// panic 横幅：顶部整宽红条 + 白字 "VM PANIC -1234"。
// scale=2 时字符宽 8px，20 字符 + 间隔 < 160，够放。
void draw_panic_banner(int code) {
    char msg[24];
    std::snprintf(msg, sizeof(msg), "VM PANIC %d", code);
    const int bar_h = 5 * 2 + 2 * 3; // 5 行字 * 2 倍 + 上下留白 3
    for (int y = 0; y < bar_h; ++y)
        for (int x = 0; x < kScreenWidth; ++x)
            g_fb[y * kScreenWidth + x] = out_color(0xF800);
    draw_text_scaled(msg, 4, 3, 2, out_color(0xFFFF), kScreenWidth);
}

} // namespace

// 每帧从 VM 日志环倒出的回调（转发到 libretro 日志）
static void vm_log_emit(const char* text, size_t len) {
    (void)len;
    // VM 日志自带换行与时间戳前缀，且同一条会重复两遍（官方宿主亦如此），
    // 这里原样转给前端日志。
    if (g_log) g_log(RETRO_LOG_INFO, "[MCA-VM] %s", text);
}

// ---- 日志辅助 -----------------------------------------------------------

static void log_printf(enum retro_log_level level, const char* fmt, ...) {
    if (!g_log) return;
    // retro_log_printf_t 是变参而非 va_list 接口，不能直接转发 va_list
    //（ap 指针会被当成第一个变参），先格式化再转发。
    char buf[512];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    g_log(level, "%s", buf);
}

// ---- libretro 必需接口 --------------------------------------------------

static bool set_pixel_format_if_needed() {
    if (g_pixel_format_ok || !g_env) return g_pixel_format_ok;
    // 必须同时校验回填值：个别前端会返回 true 却把 fmt 改成别的格式。
    enum retro_pixel_format fmt = RETRO_PIXEL_FORMAT_RGB565;
    if (g_env(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &fmt) &&
        fmt == RETRO_PIXEL_FORMAT_RGB565) {
        g_pixel_format = RETRO_PIXEL_FORMAT_RGB565;
        g_pixel_format_ok = true;
        log_printf(RETRO_LOG_INFO, "[MCA] pixel format: RGB565\n");
    } else {
        // 前端不接受 565 时不报错也不重试，直接按 libretro 默认的 0RGB1555 输出
        g_pixel_format = RETRO_PIXEL_FORMAT_0RGB1555;
        log_printf(RETRO_LOG_WARN,
                   "[MCA] frontend rejected RGB565; output 0RGB1555\n");
    }
    return g_pixel_format_ok;
}

// ---- 输入描述符 / 控制器类型 -------------------------------------------
//
// 每个 RetroPad 键只对应一个功能，一条一个标签，不做任何"一个键两种用途"。
// 玩家要换键就在 Controls 页把这个功能绑到别的物理键上，核心侧不需要开关。

// 把「RetroPad 键 → 游戏内功能」写进前端的 Controls 页。
// 不发这个，RetroArch 只显示 libretro 通用键名（B/Y/Select/Start…），
// 玩家不知道哪个是 MakeCode 的 A、B、菜单 —— 这就是"按键没法配"的直接原因。
// 注意数组要给 terminator 留位（N 条 + 1 空），越界会踩掉相邻静态变量
//（参考项目踩过：video 回调被踩成 NULL，画面永远出不来）。
static void set_input_descriptors() {
    if (!g_env) return;

    struct { unsigned id; const char* desc; } kDesc[] = {
        {RETRO_DEVICE_ID_JOYPAD_A,      "A -> MakeCode A (jump / OK)"},
        {RETRO_DEVICE_ID_JOYPAD_B,      "B -> MakeCode B (back / cancel)"},
        {RETRO_DEVICE_ID_JOYPAD_UP,     "D-Pad Up -> MakeCode Up"},
        {RETRO_DEVICE_ID_JOYPAD_DOWN,   "D-Pad Down -> MakeCode Down"},
        {RETRO_DEVICE_ID_JOYPAD_LEFT,   "D-Pad Left -> MakeCode Left"},
        {RETRO_DEVICE_ID_JOYPAD_RIGHT,  "D-Pad Right -> MakeCode Right"},
        // "Game Menu" 是游戏自己的菜单（controller.menu），
        // 与 RetroArch 的 "Menu Toggle"（呼出前端快速菜单）不是一回事，标签要能分开
        {RETRO_DEVICE_ID_JOYPAD_START,  "Start -> Game Menu (in-game menu key)"},
        {RETRO_DEVICE_ID_JOYPAD_SELECT, "Select -> Reset (restart game)"},
    };
    constexpr int kCount = (int)(sizeof(kDesc) / sizeof(kDesc[0]));

    // 每个端口一套描述符。端口 1-3 只标 6 个游戏键：START/SELECT 是全局系统键，
    // 只绑 port 0，标在别的端口上会让玩家以为 P2 能重启游戏（实际不生效）。
    // 静态数组 + terminator： lifecycle 覆盖 env 调用，越界哨兵防踩内存。
    static struct retro_input_descriptor d[kCount * kMaxPlayers + 1];
    std::memset(d, 0, sizeof(d));
    int n = 0;
    for (unsigned p = 0; p < kMaxPlayers; ++p) {
        for (int i = 0; i < kCount; ++i) {
            if (p != 0 && (kDesc[i].id == RETRO_DEVICE_ID_JOYPAD_START ||
                           kDesc[i].id == RETRO_DEVICE_ID_JOYPAD_SELECT))
                continue;
            d[n].port = p;
            d[n].device = RETRO_DEVICE_JOYPAD;
            d[n].index = 0;
            d[n].id = kDesc[i].id;
            d[n].description = kDesc[i].desc;
            ++n;
        }
    }
    d[n].id = 0;
    d[n].description = nullptr; // terminator

    g_env(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, d);
    log_printf(RETRO_LOG_INFO, "[MCA] input: %d descriptors for %u ports\n", n, kMaxPlayers);
}

// 声明端口 0-3 都支持 RetroPad：Controls 页每个玩家的 "Device Type" 才有正确选项
static void set_controller_info() {
    if (!g_env) return;
    static struct retro_controller_description types[2] = {};
    // 必须多一个终止项：libretro 的 RETRO_ENVIRONMENT_SET_CONTROLLER_INFO 数组
    // 按 port 顺序读到 types == nullptr 才停（前端不会另收长度）。少给终止项时，
    // 前端/测试宿主会越界读残留内存当指针解引用 -> SIGSEGV。
    // 2026-11-07 在 tool69 上由 gcc 12 干净构建复现（残留 0x65646f43656b614d
    // 即小端 "MakeCode"），zig/clang 产物只是那块内存恰好为 0 才没暴露。
    static struct retro_controller_info infos[kMaxPlayers + 1] = {};
    types[0].desc = "MakeCode Arcade Gamepad";
    types[0].id = RETRO_DEVICE_JOYPAD;
    types[1].desc = nullptr;
    types[1].id = 0;
    for (unsigned p = 0; p < kMaxPlayers; ++p) {
        infos[p].types = types;
        infos[p].num_types = 1;
    }
    infos[kMaxPlayers].types = nullptr;   // 终止哨兵
    infos[kMaxPlayers].num_types = 0;
    g_env(RETRO_ENVIRONMENT_SET_CONTROLLER_INFO, infos);
}

// NX 诊断（开机里程碑 / 运行期 trace）已拆到 nx_diag.h + nx_diag.cpp：
// 这里是接口层，调用点只写 MCA_NX_BOOT(...)，平台条件不在本文件出现。

void retro_set_environment(retro_environment_t cb) {
    MCA_NX_BOOT("[boot] set_environment");
    g_env = cb;
    if (!g_env) return;

    retro_log_callback log_cb = {};
    if (g_env(RETRO_ENVIRONMENT_GET_LOG_INTERFACE, &log_cb))
        g_log = log_cb.log;

    // 像素格式尽早协商：前端通常在 set_environment 阶段就已接过视频驱动，
    // 这样 load_game 之前就确定"写 565 还是 1555"，不会出现首帧用错格式。
    // 万一这个时机前端还没接，load_game 里会再试一次。
    set_pixel_format_if_needed();

    // 核心选项：本核心**没有**核心选项，输入相关的一切都在 Controls 页改。
    // 发空表而不是不发，前端日志/选项页能明确看到"0 个选项"，
    // 不会让人以为漏加载了什么。
    static struct retro_variable no_vars[] = {{nullptr, nullptr}};
    g_env(RETRO_ENVIRONMENT_SET_VARIABLES, no_vars);
}

void retro_set_video_refresh(retro_video_refresh_t cb) { g_video = cb; }
void retro_set_audio_sample(retro_audio_sample_t) { /* 用 batch 接口 */ }
void retro_set_audio_sample_batch(retro_audio_sample_batch_t cb) { g_audio_batch = cb; }
void retro_set_input_poll(retro_input_poll_t cb) { g_input_poll = cb; }
void retro_set_input_state(retro_input_state_t cb) { g_input_state = cb; }

void retro_init(void) {
    MCA_NX_BOOT("[boot] retro_init enter");
    // 3DS/Vita：静态链接平台在 VM 启动前注入 GC 堆（绕开 mmap）。
    // 其它平台这里是 (void)0，零开销零符号。
    MCA_PLATFORM_GC_HEAP_INIT();
    // PATCH 20：像素格式必须每次 init 重新协商。
    //
    // g_pixel_format_ok 是跨会话粘住的静态标志，而核心链了 -z nodelete：
    // 前端「关闭内容」不会卸载 .so，标志一直是 true。重新打开内容时前端会
    // 重建视频驱动，像素格式回到 libretro 默认的 0RGB1555 —— 我们却因为
    // 标志还粘着不再发 SET_PIXEL_FORMAT，于是继续按 RGB565 写、前端按 1555
    // 解：绿变橙黄、棕变暗青绿，整个画面色彩系统性偏移且每次都一样，
    // 只有重启前端（新进程、静态变量归零）才恢复。3DS 不重建视频驱动，
    // 所以从来没暴露。
    g_pixel_format_ok = false;
    g_pixel_format = RETRO_PIXEL_FORMAT_0RGB1555;
    g_frame = 0;
    g_game_loaded = false;
#ifdef _WIN32
    SetUnhandledExceptionFilter(mca_unhandled_filter);
    fprintf(stderr, "[MCA] module base %p\n", (void*)(uintptr_t)&retro_init);
    fflush(stderr);
#endif
    log_printf(RETRO_LOG_INFO, "[MCA] core init (route B skeleton)\n");
    MCA_NX_BOOT("[boot] retro_init done");
}

void retro_deinit(void) {
    // 保险：有些前端不调 retro_unload_game 就 deinit，这里再兜一次
    vm_stop();
    g_game_loaded = false;
    // 像素格式协商结果与本次前端会话绑定，deinit 时一并作废（见 retro_init）
    g_pixel_format_ok = false;
    g_pixel_format = RETRO_PIXEL_FORMAT_0RGB1555;
}

unsigned retro_api_version(void) { return RETRO_API_VERSION; }

void retro_get_system_info(struct retro_system_info* info) {
    MCA_NX_BOOT("[boot] get_system_info");
    info->library_name = "MakeCode Arcade (route B)";
    info->library_version = kCoreVersion;
    info->need_fullpath = false;
    info->block_extract = false;
    info->valid_extensions = "pxt64";
}

void retro_get_system_av_info(struct retro_system_av_info* info) {
    std::memset(info, 0, sizeof(*info));
    info->geometry.base_width = kScreenWidth;
    info->geometry.base_height = kScreenHeight;
    info->geometry.max_width = kScreenWidth;
    info->geometry.max_height = kScreenHeight;
    info->geometry.aspect_ratio = 4.0f / 3.0f;
    info->timing.fps = kFrameRate;
    info->timing.sample_rate = kAudioSampleRate;
    // NX 上确认两件事：前端接受的像素格式（false = 按 0RGB1555 输出）与本核心
    // 报的时序。
    MCA_NX_BOOT("[boot] av_info %dx%d fps=%d sr=%d fmt_ok=%d", kScreenWidth, kScreenHeight,
                kFrameRate, kAudioSampleRate, (int)g_pixel_format_ok);
}

void retro_set_controller_port_device(unsigned port, unsigned device) {
    if (port >= kMaxPlayers) return; // 本地多人：端口 0-3
    g_port_device[port] = device;
    g_prev_buttons[port] = 0;        // 换设备时清边沿状态，避免误发一次抬起
    log_printf(RETRO_LOG_INFO, "[MCA] port %u device -> %u (%s)\n", port, device,
               device == RETRO_DEVICE_JOYPAD ? "RetroPad"
               : device == RETRO_DEVICE_NONE ? "none"
                                             : "unsupported");
}

// ---- 存档快照（retro_serialize / rewind / runahead）------------------------
//
// v0.3.0 起核心不做存档/加载（范围收敛：只做官方模拟器同等的基
// 本功能，见 release notes）。三个符号是 libretro ABI 必导出的
// （RetroArch 逐个 dlsym，见文件尾部 static_assert），所以保留符号、
// 实现改为 stub：serialize_size 恒为 0 时前端会自动禁用
// 存档 / 回退 / run-ahead。

size_t retro_serialize_size(void) { return 0; } // 0 = 前端禁用存档/rewind/runahead

bool retro_serialize(void*, size_t) { return false; }

bool retro_unserialize(const void*, size_t) { return false; }

void retro_cheat_reset(void) {}
void retro_cheat_set(unsigned, bool, const char*) {}

// ---- 加载游戏 -----------------------------------------------------------

namespace {

// 从前端拿存档目录（GET_SAVE_DIRECTORY），失败则用系统目录，再失败用相对目录
std::string resolve_save_dir() {
    const char* dir = nullptr;
    if (g_env) {
        g_env(RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY, &dir);
        if (dir && *dir) return std::string(dir) + "/makecode_arcade";
        g_env(RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY, &dir);
        if (dir && *dir) return std::string(dir) + "/makecode_arcade";
    }
    return "makecode_arcade_data";
}

// .pxt64 镜像校验 + 启动。非 .pxt64（含 PNG 卡带）在这里统一失败：
// 前端已经按 valid_extensions 过滤过，走到这一步的多半是扩展名被改过的文件。
bool load_pxt64(const uint8_t* data, size_t size) {
    const size_t img_len = pxt64_image_length(data, size);
    if (img_len < 64) {
        log_printf(RETRO_LOG_ERROR, "[MCA] not a valid .pxt64 image\n");
        return false;
    }
    // MCA PATCH 15：把宿主预检给出的具体原因（段偏移/尺寸/VM error code）
    // 打到前端日志，load_game 明确失败而不是留一片黑屏。
    if (!vm_start_from_image(data, size, resolve_save_dir().c_str())) {
        const char* why = vm_last_error();
        log_printf(RETRO_LOG_ERROR, "[MCA] %s\n",
                   (why && *why) ? why : "failed to start VM");
        return false;
    }
    return true;
}

} // namespace

bool retro_load_game(const struct retro_game_info* game) {
    MCA_NX_BOOT("[boot] load_game enter (size=%u)",
                (unsigned)(game && game->size ? game->size : 0));
    // set_environment 里通常已经协商过；这里只兜"那个时机前端还没接"的情况，
    // 成功则升级到 RGB565，失败就继续按 0RGB1555 输出（不再只打 WARN）。
    set_pixel_format_if_needed();

    // 输入相关的声明要在前端环境就绪后发出去，Controls 页才拿得到。
    set_controller_info();
    set_input_descriptors();
    g_bitmask = g_env && g_env(RETRO_ENVIRONMENT_GET_INPUT_BITMASKS, nullptr);
    log_printf(RETRO_LOG_INFO, "[MCA] input: bitmask=%d\n", (int)g_bitmask);

    if (!game || !game->data || game->size == 0) {
        log_printf(RETRO_LOG_ERROR, "[MCA] no game data\n");
        return false;
    }

    if (runtime_available()) {
        // 换卡带（同一进程内 load 第二次）：前端只在已加载内容时才会这样调用，
        // 官方 VM 没有"停止"接口，但 vm_host 的 vm_stop() 能把线程收干净，
        // unload→load 换游戏在 test_lifecycle 里验证过。这里必须先停，否则
        // 直接把新镜像塞进去会和旧 VM 线程抢同一份全局状态 —— 以前是打一条
        // WARN 就 return true，前端以为换成功了、实际还在跑旧游戏。
        log_printf(RETRO_LOG_INFO, "[MCA] cart swap: stopping previous VM\n");
        vm_stop();
    }

    g_frame = 0;
    std::memset(g_prev_buttons, 0, sizeof(g_prev_buttons));
    g_last_panic = 0;

    const uint8_t* data = static_cast<const uint8_t*>(game->data);
    const size_t size = game->size;

    if (load_pxt64(data, size)) {
        MCA_NX_BOOT("[boot] vm started (image %u bytes)", pxt::mca_image_bytes());
        // 镜像字节数取 VM 实际拿到的长度（.pxt64 尾部还有源码映射段，比文件小）
        log_printf(RETRO_LOG_INFO, "[MCA] VM started (image %u bytes, cart %llu bytes)\n",
                   pxt::mca_image_bytes(), (unsigned long long)size);
        // 版本横幅 + trace 路径：真机上报障时先看这两行，就知道装的是哪一版、
        // 日志到底写在哪（mca_trace.log 找不到时这里会显示实际退回的位置）。
        // 指纹也放这儿：它只取决于卡带字节（打补丁之前算），真机上报"卡带不同"
        // 时两个值一对比就知道是不是换了卡带。
        log_printf(RETRO_LOG_INFO,
                   "[MCA] core version %s, cart fingerprint %08x, trace -> %s\n",
                   kCoreVersion, pxt::mca_image_hash(), pxt_vm_trace_path());
        pxt_vm_trace("=== core started ===");
        g_game_loaded = true;
        return true;
    }

    log_printf(RETRO_LOG_ERROR, "[MCA] failed to start VM\n");
    MCA_NX_BOOT("[boot] vm start FAILED");
    // 启动半途失败时 VM 线程可能已经起来了（pxt_vm_start_buffer 立刻 spawn），
    // 这里必须收掉；否则前端随后 dlclose 就是"线程跑已卸载代码"的崩溃。
    vm_stop();
    return false;
}

bool retro_load_game_special(unsigned, const struct retro_game_info*, size_t) {
    return false;
}

void retro_unload_game(void) {
    // MCA PATCH 8：必须真正停掉 VM 线程。前端卸载内容后会 retro_deinit(),
    // 再 dlclose() 核心库；VM 线程若还活着，就是在跑已卸载的代码 → 崩溃。
    // 换游戏（同一个核心加载另一张卡带）也走这条路。
    log_printf(RETRO_LOG_INFO, "[MCA] unload -> stopping VM\n");
    vm_stop();
    g_game_loaded = false;
    g_frame = 0;
    std::memset(g_prev_buttons, 0, sizeof(g_prev_buttons));
    g_prev_reset_down = false;
    g_last_panic = 0;
}

// ---- 复位 ---------------------------------------------------------------
//
// 两条路都通向"真重启"：
//   * 前端 Restart / Restart content → 这里
//   * 玩家按重置键（RetroPad SELECT，默认；可在 Controls 里改绑）→ retro_run 里
// 实现走 VM 自带的 systemReset()：清 fiber / handler 绑定 / GC 后
// pthread_exit，宿主再用原始镜像重新 pxt_vm_start_buffer()。
// 这是官方 vmStartFromUser() 的同一套机制，只是触发点不同。
void retro_reset(void) {
    g_frame = 0;
    std::memset(g_prev_buttons, 0, sizeof(g_prev_buttons));
    g_prev_reset_down = false;
    g_last_panic = 0;
    std::memset(g_audio, 0, sizeof(g_audio));
    if (runtime_available()) {
        log_printf(RETRO_LOG_INFO, "[MCA] reset -> restarting game\n");
        vm_request_reset();
    }
}

unsigned retro_get_region(void) { return RETRO_REGION_NTSC; }

void* retro_get_memory_data(unsigned) { return nullptr; }
size_t retro_get_memory_size(unsigned) { return 0; }

// ---- 每帧执行 -----------------------------------------------------------

namespace {

// M0 测试画面：滚动彩条 + 弹跳方块（M3 后替换为引擎渲染）
void render_test_frame() {
    const int stride = (g_frame / 4) % 16;
    for (int y = 0; y < kScreenHeight; y++) {
        for (int x = 0; x < kScreenWidth; x++) {
            g_fb[y * kScreenWidth + x] = out_color(g_palette[(x / 10 + y / 10 + stride) & 15]);
        }
    }
    const int bx = (g_frame * 2) % (kScreenWidth - 20);
    const int by = (g_frame * 3) % (kScreenHeight - 20);
    for (int y = 0; y < 20; y++)
        for (int x = 0; x < 20; x++)
            g_fb[(by + y) * kScreenWidth + (bx + x)] = out_color(g_palette[0]);
    for (int y = 2; y < 18; y++)
        for (int x = 2; x < 18; x++)
            g_fb[(by + y) * kScreenWidth + (bx + x)] = out_color(g_palette[15]);
}

// 读一次前端的按键状态，返回 RetroPad id 位掩码。
// 前端支持 RETRO_DEVICE_ID_JOYPAD_MASK 时一次回调拿全部按键，
// 否则逐键查询（每帧 12 次跨模块调用，弱机上有差别）。
static unsigned read_joypad_mask(unsigned port) {
    if (!g_input_state) return 0;
    if (port >= kMaxPlayers) return 0;
    if (g_port_device[port] == RETRO_DEVICE_NONE) return 0; // 前端把这个端口关掉了

    if (g_bitmask) {
        const int16_t m = g_input_state(port, RETRO_DEVICE_JOYPAD, 0,
                                        RETRO_DEVICE_ID_JOYPAD_MASK);
        return static_cast<unsigned>(static_cast<uint16_t>(m));
    }

    static const unsigned kIds[] = {
        RETRO_DEVICE_ID_JOYPAD_A,      RETRO_DEVICE_ID_JOYPAD_B,
        RETRO_DEVICE_ID_JOYPAD_X,      RETRO_DEVICE_ID_JOYPAD_Y,
        RETRO_DEVICE_ID_JOYPAD_LEFT,   RETRO_DEVICE_ID_JOYPAD_RIGHT,
        RETRO_DEVICE_ID_JOYPAD_UP,     RETRO_DEVICE_ID_JOYPAD_DOWN,
        RETRO_DEVICE_ID_JOYPAD_START,  RETRO_DEVICE_ID_JOYPAD_SELECT,
        RETRO_DEVICE_ID_JOYPAD_L,      RETRO_DEVICE_ID_JOYPAD_R,
        RETRO_DEVICE_ID_JOYPAD_L2,     RETRO_DEVICE_ID_JOYPAD_R2,
    };
    unsigned mask = 0;
    for (const unsigned id : kIds)
        if (g_input_state(port, RETRO_DEVICE_JOYPAD, 0, id)) mask |= 1u << id;
    return mask;
}

// RetroPad 掩码 → 街机按键位（BTN_*）。映射写死，换键在前端 Controls 里做。
static uint32_t map_buttons(unsigned jp) {
    uint32_t b = 0;
    if (jp & (1u << RETRO_DEVICE_ID_JOYPAD_A)) b |= BTN_A;
    if (jp & (1u << RETRO_DEVICE_ID_JOYPAD_B)) b |= BTN_B;
    if (jp & (1u << RETRO_DEVICE_ID_JOYPAD_LEFT)) b |= BTN_LEFT;
    if (jp & (1u << RETRO_DEVICE_ID_JOYPAD_RIGHT)) b |= BTN_RIGHT;
    if (jp & (1u << RETRO_DEVICE_ID_JOYPAD_UP)) b |= BTN_UP;
    if (jp & (1u << RETRO_DEVICE_ID_JOYPAD_DOWN)) b |= BTN_DOWN;
    // 菜单键：游戏内菜单（MakeCode 的 controller.menu）
    if (jp & kMenuMask) b |= BTN_MENU;
    return b;
}

// RetroPad 掩码 → 街机按键编号（platform.h KEY_*，与官方 Key 枚举一致）
// port N 的 key 加 7*N 偏移：port 0 发 1..7（player1），port 1 发 8..14（player2），
// 依此类推，正好对上 MakeCode Arcade 官方的 controller.playerN 键位分段。
// MENU 只在 port 0 发（全局游戏内菜单），其余端口的 START 在这里被跳过。
void push_button_edges(uint32_t cur, uint32_t prev, unsigned port) {
    static const struct { uint32_t mask; int key; } kMap[] = {
        {BTN_A, KEY_A},     {BTN_B, KEY_B},
        {BTN_LEFT, KEY_LEFT}, {BTN_RIGHT, KEY_RIGHT},
        {BTN_UP, KEY_UP},   {BTN_DOWN, KEY_DOWN},
        {BTN_MENU, KEY_MENU},
    };
    const int key_offset = static_cast<int>(port) * kPlayerKeyStride;
    const uint32_t changed = cur ^ prev;
    for (const auto& m : kMap) {
        // MENU 是全局游戏内菜单，只有 port 0 有；P2-P4 的 START 不发任何键。
        if (m.mask == BTN_MENU && port != 0) continue;
        if (changed & m.mask) vm_raise_key(m.key + key_offset, (cur & m.mask) != 0);
    }
}

void render_vm_frame() {
    vm_flush_logs(vm_log_emit);

    MCA_PF_BEGIN(pull);
    vm_pull_screen(g_bgra);
    MCA_PF_END(pull, MCA_PF_PULL_SCREEN);
    // BGRA32（字节序 B,G,R,A）→ 前端像素格式。先按 RGB565 打包，降级时再折成
    // 0RGB1555；两条路都只做移位/掩码，单帧 76800 像素的代价可以忽略。
    MCA_PF_BEGIN(conv);
    const bool rgb565 = (g_pixel_format == RETRO_PIXEL_FORMAT_RGB565);
    for (int i = 0; i < kScreenWidth * kScreenHeight; ++i) {
        const uint32_t px = g_bgra[i];
        const uint32_t r5 = (px >> 19) & 0x1f;
        const uint32_t g6 = (px >> 10) & 0x3f;
        const uint32_t b5 = (px >> 3) & 0x1f;
        const uint16_t c = static_cast<uint16_t>((r5 << 11) | (g6 << 5) | b5);
        g_fb[i] = rgb565 ? c : out_color(c);
    }
    MCA_PF_END(conv, MCA_PF_PIXEL_CONV);

    MCA_PF_BEGIN(audio);
    vm_pull_audio(g_audio_mono, kAudioSamplesPerFrame);
    for (int i = 0; i < kAudioSamplesPerFrame; ++i)
        g_audio[2 * i] = g_audio[2 * i + 1] = g_audio_mono[i];
    MCA_PF_END(audio, MCA_PF_AUDIO);

    const int panic = vm_panic_code();
    // -1 = 用户代码/宿主请求的重启中（systemReset 会把 panicCode 置 -1），
    // 不是真崩溃，不刷日志、不画横幅
    if (panic != 0 && panic != -1) {
        if (panic != g_last_panic) {
            log_printf(panic >= 1000 ? RETRO_LOG_WARN : RETRO_LOG_ERROR,
                       "[MCA-VM] panic code %d\n", panic);
            g_last_panic = panic;
        }
        // 横幅每帧都画：画面可能还在动（panic 不一定停帧），叠在上面最直观；
        // 重启成功后 panic 归零，横幅自然消失
        draw_panic_banner(panic);
    }
}

} // namespace

void retro_run(void) {
    MCA_PF_BEGIN(total);
    // NX 诊断开关（其他平台恒为 0）。见 nxMode() 的说明。
    const int nxmode = MCA_NX_MODE();

    if (g_input_poll) g_input_poll();

    if (g_frame == 0) {
        log_printf(RETRO_LOG_INFO, "[MCA] first retro_run\n");
        MCA_NX_BOOT("[boot] first retro_run");
        MCA_NX_RUN("[run] first retro_run (mode=%d)", nxmode);
    }

    if (runtime_available()) {
        // 重置键只认 port 0：全局操作，不能被 P2-P4 误触重启。
        const unsigned jp0 = read_joypad_mask(0);

        // 重置键：上升沿触发 VM 重启（真机右侧的 reset 小键）。
        // VM 没有 stop 接口，这里走 runtime 里 systemReset() 的重启路径，
        // 线程退出后由 vm_poll_restart() 用原始镜像重新启动。
        const bool reset_down = (jp0 & kResetMask) != 0;
        if (reset_down && !g_prev_reset_down) {
            log_printf(RETRO_LOG_INFO, "[MCA] reset button -> restarting game\n");
            vm_request_reset();
        }
        g_prev_reset_down = reset_down;

        if (vm_poll_restart()) {
            // 重启那一刻：VM 线程刚创建，画面/音频还没产出
            std::memset(g_prev_buttons, 0, sizeof(g_prev_buttons));
            g_last_panic = 0;
            std::memset(g_audio, 0, sizeof(g_audio));
            std::memset(g_fb, 0, sizeof(g_fb));
        }

        if (!reset_pending()) {
            // 每个端口独立读、独立边沿检测，发各自玩家段的 keycode。
            for (unsigned port = 0; port < kMaxPlayers; ++port) {
                const uint32_t buttons = map_buttons(read_joypad_mask(port));
                push_button_edges(buttons, g_prev_buttons[port], port);
                g_prev_buttons[port] = buttons;
            }
        }

        // 重启等待期间**也必须继续拉帧**。上游 pxt 的屏幕是"生产者等消费者"
        // 模型：WDisplay::update() 里会等前端把上一帧取走（pxt_screen_get_pixels）。
        // 我们以前在这里一行 else if 跳过了拉取 —— VM 线程于是永远停在取帧等待里，
        // 连 mcaResetRequest 都读不到，重置就这么死住了（真机上"按重置后画面
        // 冻住、不崩不退"）。离线时拉取会立刻返回黑屏+静音，代价可忽略。
        if (nxmode != 3) {
            render_vm_frame();
        } else {
            // 诊断模式 3：完全不碰 VM 的数据通路（不取帧、不取音频）。
            // 用来判断"堆被写坏"是否发生在 pxt_screen_get_pixels /
            // pxt_get_audio_samples 这两条跨线程拷贝上。
            std::memset(g_fb, 0, sizeof(g_fb));
            std::memset(g_audio, 0, sizeof(g_audio));
        }
    } else {
        render_test_frame();
        std::memset(g_audio, 0, sizeof(g_audio));
    }

    if (nxmode != 2 && g_audio_batch) g_audio_batch(g_audio, kAudioSamplesPerFrame);
    MCA_PF_BEGIN(video);
    if (nxmode != 1 && g_video)
        g_video(g_fb, kScreenWidth, kScreenHeight, kScreenWidth * sizeof(uint16_t));
    MCA_PF_END(video, MCA_PF_VIDEO);

    // 每 30 帧一行运行期 trace（0.5 秒一次），写完再动堆：
    // 探针如果崩了，文件最后一行就是崩溃帧号。
    if ((g_frame % 30) == 0) {
        MCA_NX_RUN("[run] f=%u online=%d thr=%d up=%d panic=%d mode=%d sp=%p",
                   g_frame, (int)vm_online(), (int)vm_thread_alive(),
                   (int)runtime_available(), vm_panic_code(), nxmode,
                   (const void*)&nxmode);
#if defined(MCA_NX_DIAG)
        void* hp = std::malloc(24);
        if (hp) std::free(hp);
#endif
    }

    MCA_PF_END(total, MCA_PF_FRONT_TOTAL);
    g_frame++;
#ifdef MCA_PROFILE
    if ((g_frame % MCA_PROF_EVERY) == 0) mca_prof_report();
#endif
}

// ---- 导出符号完整性守卫 -------------------------------------------------
//
// RetroArch 加载 core 时逐个 dlsym 下面这 25 个符号，缺任何一个都会
// "Failed to load symbol: ..." 直接放弃加载 —— 图形界面下没有任何提示，
// 表现为"RetroArch 无声退出"（曾在缺 retro_reset 时踩过：M3 只核对了 14 个）。
// 这里把全部符号强制引用一次：函数名拼错、被误删或漏实现时在编译期就报错，
// 而不是等真机上前端静默崩掉。
// 改 ABI 时同步更新 tools/inspect_binary.py 的 REQUIRED。
namespace {
typedef void (*abi_fn_t)(void);
const abi_fn_t kCoreAbi[] = {
    (abi_fn_t)retro_init,
    (abi_fn_t)retro_deinit,
    (abi_fn_t)retro_api_version,
    (abi_fn_t)retro_get_system_info,
    (abi_fn_t)retro_get_system_av_info,
    (abi_fn_t)retro_set_environment,
    (abi_fn_t)retro_set_video_refresh,
    (abi_fn_t)retro_set_audio_sample,
    (abi_fn_t)retro_set_audio_sample_batch,
    (abi_fn_t)retro_set_input_poll,
    (abi_fn_t)retro_set_input_state,
    (abi_fn_t)retro_set_controller_port_device,
    (abi_fn_t)retro_reset,
    (abi_fn_t)retro_run,
    (abi_fn_t)retro_load_game,
    (abi_fn_t)retro_load_game_special,
    (abi_fn_t)retro_unload_game,
    (abi_fn_t)retro_get_region,
    (abi_fn_t)retro_serialize_size,
    (abi_fn_t)retro_serialize,
    (abi_fn_t)retro_unserialize,
    (abi_fn_t)retro_cheat_reset,
    (abi_fn_t)retro_cheat_set,
    (abi_fn_t)retro_get_memory_data,
    (abi_fn_t)retro_get_memory_size,
};
static_assert(sizeof(kCoreAbi) / sizeof(kCoreAbi[0]) == 25,
              "libretro core must export exactly the 25 symbols RetroArch dlsym's");
} // namespace
