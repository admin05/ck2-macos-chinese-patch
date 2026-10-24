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
