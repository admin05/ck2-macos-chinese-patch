# macOS 字体启动诊断记录

测试日期：2026-10-23

游戏：Steam macOS 版 Crusader Kings II

测试方式：在 CK2 启动器的 Mods 页中单独启用对应诊断 mod。

## 测试结果

| 启用的 mod | 结果 |
| --- | --- |
| `CK2 Chinese Font Assets Only Test` | 可以进入主菜单。 |
| `CK2 Chinese Font Only Test` | 无法进入主菜单；启动过程中闪退。 |

以上为用户实测结果。测试时应确保没有同时启用其他 mod。

## 当前判断

Assets Only 测试包含字体 DDS/FNT 资源，不包含字体 GFX 定义；Font Only 测试在这些资源基础上增加主界面 `fonts.gfx` 定义。因此两者结果的差异将排查重点指向 `fonts.gfx` 中的字体注册或 sprite 定义。当前结果尚不能证明具体是哪一条定义导致退出，也不能据此判断双字节文本支持已经解决或是这次闪退的原因。

## 下一步计划

1. 将中文包的 `interface/fonts.gfx` 与同版本原版文件逐项比较，检查字体名、sprite 名称、路径和定义格式。
2. 从最小的 `fonts.gfx` 开始逐步恢复定义，每次只加入一组并启动游戏，确定触发退出的定义或资源引用。
3. 每轮在 CK2 传统启动器的 Mods 页中只启用一个诊断 mod，并记录是否到达主菜单及对应的 `error.log`、`system.log`、`text.log`。
4. 当字体 GFX 定义能够稳定进入主菜单后，再单独恢复中文词条覆盖，继续验证双字节字符的解析、字形绘制、字宽与换行。

这次仅记录测试结果与计划；没有修改补丁代码或诊断构建逻辑。

## 2026-10-24 最小字体定义测试

用户启用 `CK2 Chinese Font Common Only Test` 后报告启动闪退。对应日志更新时间为 08:39：`error.log` 只有分辨率低于最小值的提示；`setup.log` 加载完 GUI 定义并记录两个 Portrait Offset 文件后结束；`text.log` 没有字体或 GFX 解析错误。`settings.txt` 的 `last_mods` 确认本次只启用了这个诊断 mod。未找到对应的 macOS DiagnosticReports 崩溃报告，因此日志不足以确认退出原因。

复核发现初版最小测试包只包含一个 `common` bitmapfont 定义，可能遮蔽同路径下原版 `interface/fonts.gfx` 的其它定义。该次闪退不能用于判断单独的 `common` 字体映射是否可用。构建器现改为读取用户本机原版 `fonts.gfx`，保留完整原版内容，只将 `common` 的 `fontname` 改为 `zh-hans-16`。用户使用修正后的 `CK2 Chinese Font Common Only Test` 可以进入游戏；该包不含本地化词条，因此不会显示中文，结果符合测试包预期。

下一步启用独立的 `CK2 Chinese Common Font and Text Test`。它在同一字体映射和资源基础上加入 11 条带 `T-` 标记的中文菜单覆盖，不依赖完整中文字体注册表。关闭其它 mod 后单独启用该包，观察主菜单文字是否以 `T-` 加中文显示。

## 2026-10-24 多字节文本显示结果

用户启用 `CK2 Chinese Common Font and Text Test` 后可以进入游戏，但菜单中文显示为类似 `T-US~N8nb` 的乱码。`settings.txt` 确认只启用了该测试 mod；`text.log` 中出现测试 key 的重复定义记录，且没有 `TEXT ERROR`，说明本地化覆盖已被读取。

测试 CSV 中“单人游戏”的内容使用 glyph token：`10 55 53 10 BA 4E 10 38 6E 10 0F 62`。`0x10` 前缀后的值直接对应字形 ID；其它前缀还带有编码偏移，计算方式为原始 little-endian 值，加上 `0x12/0x13` 模式的 `0x900`，再减去 `0x11/0x13` 模式的 `0x0F`。例如“继续”的 `0x12 E7 75` 解码为 glyph ID 32487（U+7EE7）。字体子集生成器原先忽略了这些偏移，现已修正并重新生成字体包。

单字节探针的 MacRoman 对齐版仍显示拉丁/标点字形。日志确认本次只启用了该探针且本地化 key 已加载，因此单字节资源方案不能解决问题。

已构建一个版本限定的原生 hook 原型。它只在 CK2 3.3.5.1 指定的 `CBitmapFont::RenderToScreen` 内部 `strncpy` 调用处生效，将匹配的 glyph token 改写为一个字形 ID 和两个零宽填充字节，保持字符串长度不变。hook 检查主函数序言及调用点字节；启动脚本另校验可执行文件 SHA-256。测试 mod 使用重映射字体，不修改 Steam 游戏文件。选中 `CK2 Chinese Native Multibyte Hook Test` 后，须从 Steam 启动；`scripts/run_ck2_multibyte_test.sh` 仅做版本预检并输出 Steam Launch Options 参数。hook 状态记录在 `/private/tmp/ck2-multibyte-hook.log`。

第一次运行 hook 在 2026-10-24 12:21:23 崩溃。崩溃报告显示调用栈位于 `SteamAPI_Init` -> `CIPCToolMachClient::GetSteamPath`，`strncpy` 长度为 1024；`hooked_strncpy` 连续递归 1778 层后栈溢出，尚未进入字体渲染函数。原因是强制 flat namespace 后，`dlsym(RTLD_NEXT, "strncpy")` 又解析回 interpose 本身。移除 flat namespace 后，dyld 环境仍把查询重定向到 hook；hook 现检测这种情况并自行实现 `strncpy` 的有界复制和 NUL 填充，避免递归。

从 Codex shell 直接执行游戏二进制时，即使不注入 hook，也会在 `InitializeLogging` 抛出 `CFileException`；这证明该错误来自绕过 Steam 的启动方式。之前建议的 `DYLD_INSERT_LIBRARIES="..." %command%` 不是 macOS Steam 可执行的 shell 赋值语法，因此 Steam 把赋值字符串当作程序路径并报告 OS Error 260。现加入 `steam_ck2_multibyte_wrapper.sh`：Steam 启动该 wrapper 后，它用 `open --env` 启动 CK2 app bundle，并合并 Steam 自身和补丁的 `DYLD_INSERT_LIBRARIES`。运行预检脚本，将输出的 wrapper 路径填入 Steam Launch Options；从 Steam 启动并保持只启用 hook 测试 mod。随后检查 hook 日志是否记录 `decoded ... glyph tokens`，再验证菜单字形。

2026-10-24 14:00 的测试已进入菜单，但截图仍乱码。hook 日志只有 `CK2 3.3.5.1 RenderToScreen hook armed`，没有 `decoded ... glyph tokens`，说明 dylib 已加载但 interpose 没有接管 CK2 的 `strncpy` 调用。wrapper 现增加 `DYLD_FORCE_FLAT_NAMESPACE=1`；需要重启 Steam 游戏，确认 hook 日志出现解码计数后再检查菜单字形。

为定位 interpose 是否生效，hook 现会记录启动时 `DYLD_FORCE_FLAT_NAMESPACE` 值以及前 32 次 `strncpy` 调用的返回地址偏移、长度和是否匹配目标调用点。下一次测试后检查 `/private/tmp/ck2-multibyte-hook.log`；若没有 `strncpy hit` 行，表示 interpose 仍未进入；若有但没有 `target=yes`，则需调整调用点定位；若出现 `decoded`，再看截图确认字形映射。

2026-10-24 15:30 的日志确认 interpose 生效且 `flat namespace=1`，但前 32 次命中均为启动期的小缓冲区调用，没有解码记录。诊断版 hook 现另记录前 32 次 `size=2048` 的调用及其相对地址；需重启游戏取得这些记录，以确认目标字体函数的调用地址是否与静态反汇编位置一致。

2026-10-24 19:03 日志显示 `size=2048` 的调用确实来自目标返回地址 `0xe40ff5`，与静态反汇编相符，但没有 glyph 解码记录。`system.log` 已到 `Running application...`，未发现同一时段的 CK2 `.ips` 崩溃报告。前 12 条渲染输入只是 DLC 英文名，采样窗口扩大到前 128 条，并会记录无法映射的 glyph ID，以覆盖主菜单按钮。

后续日志的前 128 条样本仍是启动页面英文/DLC 文本，无法判断测试按钮文本在进入 renderer 时的字节内容。hook 现会单独记录前 32 个以 `T-` 开头的输入字节，验证测试覆盖是否到达这个渲染入口。

## 2026-10-24 按钮纹理渲染修正（v2）

20:24 的真实游戏日志仍未出现 `T-` 输入或解码记录。检查本机 Steam 安装的同一 SHA-256 二进制及原版 GUI 后，发现原有测试有两个遗漏：

- 主菜单按钮使用 `vic_22`，部分菜单使用 `vic_18`；原测试只替换 `common` 字体资源。因此原版按钮字体没有对应的重映射中文字形。
- `CBitmapFont::RenderToTexture`（偏移 `0xe3edbc`）在入口通过 `CString` 复制文本，随后自己计算字宽并绘制按钮纹理，没有经过被拦截的 `RenderToScreen/strncpy` 路径。只扩大后者的日志采样无法覆盖按钮。

v2 保留原版完整字体定义及颜色等属性，把资源 `common/vic_18/vic_22` 分别映射到 `zh-hans-16/18/24`，同时处理 GUI 缩放的资源引用。构建时检查六个字体都包含全部 21 个测试中文字形。

新增的 `memcpy` interpose 只在直接返回地址为 `0xa9c40`、上一层返回地址为 `0xe3ee04` 时转换，即 `RenderToTexture` 的初始 `CString` 复制。四种 glyph token 都转成一个重映射字形加两个零宽填充字节，保持字符串长度、分配及索引一致。对其它调用保持复制语义；启用前另检查构造函数的栈帧序言及两个调用点的指令字节。不修改磁盘上的游戏程序。

验证已通过：三项回归测试（字体属性保留、六个字体和 CSV 打包检查、原生双层调用路由），其中原生测试开启 AddressSanitizer 和 UndefinedBehaviorSanitizer，覆盖四种编码、短尾 token、长缓冲区、边界哨兵、关闭 hook 和非目标调用；dylib 通过 `-Wall -Wextra -Werror` 构建；11 条本地化词条通过目标游戏版本校验。

原生测试包及 dylib 已在本机更新。自动读取 Steam 窗口时 ScreenCaptureKit 返回 `-3811`，未能继续游戏画面验证，因此目前只确认构建和自动测试通过，不能声称真实游戏中文已显示正确。下次须从 Steam 启动，保持只选中 `CK2 Chinese Native Multibyte Hook Test`，在 `hooks armed (v2)` 之后检查 `texture input` 与 `texture decoded`，并核对实际按钮画面。原生模拟测试使用独立的 `/private/tmp/ck2-multibyte-fixture.log`。

当前游戏目录为 `/Users/cen/Library/Application Support/Steam/steamapps/common/Crusader Kings II`，旧的 `/Volumes/Data/SteamLibrary` 路径当前不存在。可以单独安装本轮测试包，避免依赖未构建的其它诊断包：

```sh
python3 scripts/build_native_multibyte_test.py --game-dir "$HOME/Library/Application Support/Steam/steamapps/common/Crusader Kings II"
./scripts/install_test_mod.sh --native-only --update
python3 -m unittest discover -s tests -v
```

## 2026-10-24 20:49 启动崩溃与 v3 修正

用户提供的报告显示，v2 在 Rosetta 下启动约 0.11 秒后退出，调用栈为 `__malloc_init -> malloc_zone_register_while_locked -> hooked_memcpy + 61 -> _tlv_bootstrap_error`。程序尚未进入游戏或字体初始化。

反汇编确认 `-O2` 把 `inside_hook` 的线程局部变量解析调用提前到了 `hook_ready` 的条件跳转之前。即使源码写了短路条件，系统内存分配器在 libSystem 初始化早期调用被拦截的 `memcpy` 时，仍会触发尚未可用的 TLV 引导入口。此前的原生模拟测试在运行时初始化后执行，未覆盖这个阶段。

v3 将线程局部变量访问、解码和日志封装到禁止内联的处理函数。`memcpy` 与 `strncpy` 两个 interpose 入口均先检查原子就绪标记及目标返回地址，只有已初始化的游戏渲染调用才能进入处理函数。新增主映像 UUID 与 TEXT 覆盖范围校验，在读取游戏固定偏移前排除其它程序。日志版本标记为 `v3 bootstrap-safe`。

新增真实 dyld 注入回归：把生产编译选项构建的 dylib 注入独立 x86_64 程序，覆盖普通及 flat namespace，并验证 memcpy、strncpy、malloc、构造函数和 TLS 能正常运行至 main。修复前 dylib 在同一测试中返回 `-6/SIGABRT`；修复后返回 `0`。测试也检查非目标程序被安全禁用，并检查两个入口的反汇编不含 TLV 访问。当前共四项回归测试通过，原有 ASan/UBSan 测试及严格编译继续通过。

本机 Steam wrapper 引用的 dylib 已重新构建为 v3，测试 mod 保持安装。Steam 启动参数无需变更。此次确认的是启动回归的复现和修正；CK2 主菜单画面及中文显示仍需从 Steam 重新启动核对。

## 2026-10-24 21:56 文件列表内存破坏与 v4 修正

最新真实游戏报告 `ck2-2026-10-24-215642.ips` 显示 v3 已完成 hook 初始化，退出栈变为 `CDLCManager::Initialize -> VFSEnumerateFilesRecursive -> PHYSFS_freeList -> malloc_report -> abort`，发生在 DLC 文件列表释放阶段，尚未进入渲染。此前的 TLV 引导错误没有再次出现。

运行时探针确认 macOS 的 `memcpy` 和 `memmove` 都被同一个 interpose 入口替换。v3 的前向 `REP MOVSB` 未保留 `memmove` 在目标地址高于源地址时的重叠复制语义，会复制出重复指针。游戏 `_enumFilesCallback` 的 `0xf8991e` 调用点正是把文件名指针数组向右移动一个位置的 `memmove`；随后释放列表便可能重复释放指针。

v4 对向高地址移动的重叠区域从尾部逐字节复制，其余路径保留前向复制；所有路径继续避免 libc 递归与启动早期的 TLS 访问。新增真实 dyld 注入测试覆盖 4 字节至 64 KiB、多种偏移、两个移动方向、原地/零长度移动，以及文件列表插入后的内容校验和逐项释放。v3 在同一测试的重叠内容校验处返回 `-6/SIGABRT`；v4 返回 `0`。普通与 flat namespace 均通过，当前五项回归测试及严格编译通过。

本机 wrapper 引用的 dylib 已更新为 `v4 overlap-safe`，测试包内容与已安装文件一致，Steam 启动参数无需改动。再次尝试控制 Steam 窗口时，ScreenCaptureKit 仍返回 `-3811`，因此本轮未完成 CK2 主菜单画面验证；上述结果确认的是已复现的内存复制回归已修正，不能替代完整游戏启动验证。

## 2026-10-25 中文显示成功（用户实测）

用户反馈本轮已成功显示中文，并提供 `IMG_4407.HEIC`。真实游戏日志记录 `v4 overlap-safe` 已启用，`RenderToTexture` 收到单人游戏、多人游戏、设置、制作人员、新游戏、载入游戏、返回、开始游戏等测试词条，并记录每条 2–4 个 glyph token 的解码；`system.log` 已记录 `Running application...`。用户实测和实际输入日志共同确认最小菜单中文字形路径已打通。

已解码查看用户照片，画面可明确辨认 `T-单人游戏`、`T-多人游戏`、`T-设置`、`T-制作人员`；`Quit` 和 `Content Settings` 仍为英文。照片只作为验证证据，未纳入仓库。当前实际环境为 Apple Silicon Mac17,3、macOS 26.5.1，CK2 为 Rosetta 下的 x86_64 程序；早期 README 的 Intel/macOS 15.6 盘点不能代表当前主机。

该结果验证范围为当前 11 条测试词条，不能等同于完整游戏汉化、地图文字、长提示框和换行均已完成。下一阶段先补齐菜单和设置界面实际使用的 key，继续保持版本校验及启动/重叠复制回归测试。

## 2026-10-25 菜单与设置扩展（待实机复测）

测试词条从 11 条增加至 49 条，保留 `T-` 标记。新增退出游戏（正确 key 为 `text2.csv:FE_EXIT`）、确定/取消/是/否、主机/加入、本地/云端，以及设置界面的图像、音量、控制、分辨率、刷新率、窗口模式、滚动缩放、自存档等短标签。英文 key 和原文来自本机对应 CSV，中文及编码来自已保存的社区包，新增翻译未使用合成示例。长提示、地图与完整游戏汉化不在本轮范围。

新增字体资源映射 `arial15 -> zh-hans-14`，以覆盖设置中的 `small/small_white`。原生包直接从原始字库按本次映射生成六个字体子集，避免依赖旧的 11 词条字体包。当前需 95 个重映射字形，低于现有 123 字形容量。扩大词表会改变部分字节 ID，因此 dylib 与测试 zip 必须配套更新，不能混用旧版本。

五项回归测试继续通过，并扩展为检查全部 95 个字形的 C 转换结果，以及六个字体中每个映射字形的原始 atlas 坐标和 advance。保留此前真实 dyld 启动、双向重叠移动、文件列表释放和 ASan/UBSan 检查。本机成功的 11 词条基线已另存至被 Git 忽略的 `native/build/verified-v4/`，包含 dylib、zip、CSV 及映射头文件。

49 词条扩展包通过构建、打包及版本校验，但尚未取得扩展设置界面的实机显示结果。Steam 启动参数和 mod 选择不变；下一轮应检查退出按钮及设置界面音量/图像/控制标签，观察漏字、间距和换行。`Content Settings` 在本机 GUI 中使用字面文本，本轮未修改 GUI 文件，仍可能显示英文。

## 2026-10-25 去除诊断标记与第一批游戏内汉化（v5）

用户确认 49 词条版的退出按钮与设置界面已能显示中文，并要求去掉中文前的 `T-`、继续汉化游戏内容。该前缀原用于区分原版文本与本项目覆盖，不属于译文。生成器现默认使用空前缀；仅 `--marker T-` 显式启用时保留。字形采集不再依赖前缀，颜色控制字节 `0xA7`、占位符与普通 ASCII 保持原样，只把实际 glyph token 纳入映射。

首批增加 22 条游戏内文本，覆盖 `menubar.gui` 的暂停菜单：保存游戏、快速保存、储存并退出、游戏选项、放弃游戏、消息设置、返回游戏，以及退出桌面、保存和消息显示的短提示；另覆盖压缩游戏数据、恢复默认值、全部、SAVE/START/QUIT 通用操作。总计 71 条文本、118 个映射字形，未超过 123 容量。英文 key/原文核对本机 CSV，中文继续使用已保存社区包的原始译文与编码，TSV 中旧 `EXIT` 的“退出”说明同步为实际包内的“关闭”。

游戏内菜单使用的 `Arial12` 资源新增映射到 `zh-hans-14`。尝试加入存档文件名标签时，构建检查发现装饰字体缺少 U+FF1A 全角冒号，故暂缓该条，保留原版文字，不伪造或替换字形。完整人物、领地、事件、外交及地图文本仍未启用；必须先解决字形容量与更多布局路径。

渲染到屏幕的解码改为先执行原有有界复制，再原地转换已复制字节，避免旧临时缓冲区在满 2048 字节输入尾部写终止符越界。ASan/UBSan 检查新增完整/截断 token、无 NUL 的 2048 字节缓冲区和尾部哨兵；同时保留 dyld 引导、memcpy/memmove 重叠复制和文件列表释放测试。新增无前缀与可选前缀 CSV、颜色控制码保持、TSV 与全部实际译文一致性检查，共七项测试通过。

本机 49 词条成功基线在修改前已保存至 `native/build/verified-settings-49/`，包含动态库、zip、CSV、映射头。新配套 zip 已安装，动态库标记为 `v5 clean Chinese`。下一轮从 Steam 启动，保持同一 mod 与启动参数，确认主菜单不再出现 `T-`，并在游戏内按 Escape 检查保存、快速保存、返回游戏等按钮及短提示。本轮自动检查通过，新增游戏内画面尚未由用户实测。

## 2026-10-25 16 位字形扩容原型

只读反汇编确认，CBitmapFont::ParseFontFile 会把字体记录按 char id 写入对象内部的 256 项指针表；RenderToScreen、RenderToTexture、GetWidthOfString 和 GetActualRequiredSize 均从输入中取一个无符号字节，再用 table[byte] 查字形。因此，当前 123 个可映射位置是游戏寻址路径的限制，而不是 BMFont 文件只能保存 123 个字形。

全量社区包审计结果：约 83,547 条含 glyph token 的记录，4,174 个不同字形；普通 16 号字体包含 7,368 条字形记录，除少量缺字外足以覆盖主要汉化字集。审计脚本为 scripts/audit_extended_glyphs.py，仅读取归档和字体，不改游戏。

已建立独立 16 位原型 native/extended/ck2_wide_text.c：字形 ID 使用完整 uint16_t，按升序二分查找；布局使用原始 x/y、offset、advance、lineHeight；支持四种 CK2 token、颜色控制、显式换行、CJK 宽度换行、测量模式、缺字和溢出报告。scripts/build_extended_glyph_prototype.py 从真实字体和真实本地化记录生成 7,368 字形 fixture，并选出 512 个实际汉字作为扩容探针。tests/native_wide_text_test.c 在 ASan/UBSan 下验证 512 个不同 CJK 字符、全 BMP ID 查找、四种 token、颜色、换行、截断 token、缺字、未解析变量、输出容量和随机输入；测试结果通过。

原型输出是独立动态库和数据 fixture，不通过 DYLD_INSERT_LIBRARIES 注入 CK2，也不改变当前可运行补丁。下一步应针对同一 SHA-256 的 CK2 3.3.5.1，先在宽度函数和屏幕绘制函数中验证扩展字形表，再接入纹理绘制和所需尺寸计算；任何一个路径仍按单字节索引时，都不能加载完整汉化。

## 2026-10-25 继续汉化：达到单字节上限

在不增加新字形的条件下，从角色和消息界面选择了 14 条实际使用词条：角色、存档、消息设置、主菜单、角色姓名、角色列表等。测试包现有 85 条译文，字形映射从 118 增至 123，构建、版本校验和七项回归测试全部通过，并已安装到用户 mod 目录。

这批已达到单字节兼容方案上限。任何继续加入的中文如果引入新字形，构建器会拒绝超过 123；因此下一步不能继续堆叠词条，需要先把 16 位原型接入 CK2 的字形表、宽度计算、屏幕绘制、纹理绘制和所需尺寸路径。当前 Native Hook 仍是稳定可运行版本，未被替换。

## 2026-10-25 实际渲染路径的扩容实验

新增独立的 `native/extended/ck2_extended_runtime.c` 与寄存器桥接，接入六处字形 MOV、字宽和所需尺寸入口。完整字形记录存放在外部表，共 7,463 个不同 ID，游戏原始 256 项数组和 FNT 解析范围保持有界。独立包在主菜单左侧增加 600 个不同汉字的 30 行测试区，保留既有 85 条译文；稳定版 dylib、zip、启动参数均保留。

原始游戏字宽和尺寸指令已在本地 x86_64 fixture 中通过 600 汉字 × 六字体测试，并通过 ASan/UBSan、六入口上下文、全字形编码、签名拒绝、dyld 初始化和重叠移动检查。共 11 项自动测试通过。修正了续字节空记录的高度：0 会被游戏作为分隔符处理，实验版使用 -1，使其不绘制且不拆词。此证据不能替代实际 CK2 画面验证。

产物位于忽略的 `native/build/extended-runtime`。原游戏机器码只从用户本机提取到本地测试目录，不纳入提交。Steam 切换、观察位置及恢复稳定版步骤见 [扩容实验说明](wide-experiment.md)。地图、3D、完整长文本与全部汉化词条尚未启用。

### 2026-10-25：首次扩容画面只显示部分字形

用户照片 IMG_4412.HEIC 显示约 7 行汉字，日志记录真实游戏已安装六处字形查询及两个测量入口，但屏幕渲染每次仅收到 391 字节、解码 121 个字形。600 字验收未通过，不能把已加载外部字形表当作容量验证成功。

生成的旧 probe token 载荷含有 `$`、方括号、反斜杠、颜色控制字节等本地化语法，可能在进入渲染入口前被解释或删除。修正版对 probe 选择等价编码以避开这些字节，并拆成 30 条编号短记录及文本框，每条 20 个汉字。12 项回归检查通过，包括整个 CJK 范围的安全 token 往返、打包的 600 个唯一字形与逐行 GUI 引用。修正版的实际画面仍待从 Steam 重启后确认；真实本地化解析及界面裁剪不能只靠原始字宽/尺寸指令测试覆盖。

### 2026-10-25：IMG_4413 缺行与 ASCII 消失，扩大字形覆盖检查

第二次照片中汉字明显增多，但标题、行号未显示。最新真实游戏启动的解码日志以 29 条记录为周期，25 条为 20 字、2 条为 18 字、另有 11 字和 12 字各一条，共 559 字；不能认定 600 字通过。该日志总数是进入解码的字数，不代表已逐个核对屏幕像素。

核对本机原始指令发现两处问题。其一，实验版给 FNT 新增了 `chars count`，而 `CBitmapFont::ParseFontFile` 在 `common` 字段之后直接比较 `char`；不匹配便退出字形循环，导致依赖游戏内字节表的 ASCII 不加载。修正版移除该记录，沿用稳定版的字体文件结构。其二，`CTextFormat::ParseFromString` 除 `$` 等 ASCII 语法外，还将 `0x80` 和 `0xBD` 识别为格式分隔符。修正版对全部实验词条及探针重编码，避开这两个字节及空白控制，并保留真正的变量、颜色指令。

新增隔离 fixture，执行从本机提取的原始文本格式状态机，以 CString 存储、内存分配和预留 vector 容量辅助函数隔离环境依赖。六套字体共同支持的 4,084 个不同 CJK 汉字均按原字节返回；旧编码的 `0x80`、`0xBD` 负例确实进入格式分支。原游戏字宽、所需尺寸及六查询上下文也扩展至这 4,084 字与六套字体。该测试不覆盖真实 CSV 加载、字体加载或 OpenGL 绘制的全部过程。

实机探针提供七个互不重复的页面，每页最多 600 字，最后一页 484 字，合计覆盖六套字体共同支持的全部译文 CJK 汉字。游戏日志首次记录每行编号、字节数、解码数及内容指纹；`scripts/check_wide_probe.py` 对照当前 manifest 拒绝缺行、截断、错页和旧会话。日志通过仍需配合画面。修正版尚待重启实测，不能把自动检查结果写成实机验收成功。

进一步覆盖审计发现语料实际有 4,145 个 CJK 汉字，七页的 4,084 字是六套字体的交集。全部字体均缺少 `亶卲嚩墯婼巿榸毾跢` 这 9 字，装饰字体另缺 52 字。构建输出独立 `coverage.json`，同时在 manifest 中列出各字体缺字与全部排除项；测试检查这些集合完整且不混入通过项。缺字尚未补入图集。

### 2026-10-25：IMG_4415 与主菜单七区合并测试

照片已显示英文标题及 `01:` 至 `30:`，确认 ASCII 字体记录修正有效。检查器仍拒绝本次 600 字验收：第 04 行为 5 字节、0 个 token，第 12 行为 38 字节、11 个 token；其余 28 行各 20 字，共 571 字。对照构建包，两行输入正好在首个 `~` 载荷字节之前结束。构建器现同时避开 `~`，整个 CJK 范围的往返检查加入该条件；隔离文本格式状态机未覆盖的加载/展开阶段仍需实机确认。

用户要求取消翻页，默认主菜单改为同时显示原七页的七个编号区块，合计 205 行、4,084 个不同汉字。四列位于左右两侧，中间留给菜单；深色半透明底板和白色 14 号字改善地图背景上的辨识度。当前目标为 1920×1200、GUI 缩放 1 倍。自动检查使用真实字体字宽与高度确认每行装得下，检查所有区块及文本框在画面内且互不重叠。

每行现在使用 `1.01:` 格式；日志按组号和行号分别去重及校验。新增原生复制路径 fixture，完整运行 4,084 字七区的有界复制、真实 token 转换与日志输出，重复三遍仍仅记录 205 行；检查器能通过完整数据，并拒绝同一输入中人为截断的第 1 组第 04 行。所有字仍使用独立短记录，最长 66 字节。默认构建和安装一次即可测试所有区块，仍需实际游戏画面与日志共同验收。

### 2026-10-25：IMG_4417 全量输入通过，第 3 区有宣传窗口遮挡

最新真实游戏启动的逐行检查首次全部通过：第 1—6 组各 30 行、600 字，第 7 组 25 行、484 字，共 205 行、4,084 字；每行字数、字节数及内容指纹均与 manifest 一致。此前失败的 `1.04:` 和 `1.12:` 现在各为 20 字、66 字节。照片中七个区块和中文菜单均出现，仍有第 3 区右侧被“Buy CK3 Now”宣传卡覆盖，因此仅确认输入与解码完整，未将本次记作全部字形的目视验收通过。

遮挡来自独立文件 `interface/mainmenu_rtt.gui` 的 `rtt_browser_window`，它在 `frontend.gui` 主菜单之上显示。实验构建器新增这一文件的局部位置覆盖，将宣传窗口移到屏幕外；所有窗口、浏览器、按钮和文字控件定义保留，仅改一处坐标。布局检查核对该文件除坐标外与原版完全相同。重启后仍需确认第 3 区完整可见。

本次日志、manifest、覆盖报告与当时的实验产物保存到忽略的 `native/build/wide-evidence/IMG_4417/`，其中结果记录区分 `transport_check=passed` 和仍受遮挡的目视状态。尚未通过长文本、动态变量、地图及所有缺字图集的完整验证。
