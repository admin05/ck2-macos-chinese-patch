# CK2 macOS 中文补丁

项目代号：`ck2-macos-chinese-patch`

当前包的安装、Steam 启动参数及重点检查位置见 [当前版本测试步骤](docs/latest-test.md)。

最新工作进度、验证结果和下一步计划见 [当前进度与下一步计划](docs/progress.md)。 2026-10-30 审计：包含社区基础汉化的文本 key 覆盖率约 **99.4%**（83,152 / 83,691），该比例不代表全部游戏内容已经完成实机验收。统计口径见进度文档和 [审计快照](docs/localisation-coverage.json)。

为《Crusader Kings II》（CK2）制作 macOS 可用的中文补丁。2026-10-27 用户确认正常游戏界面汉化测试通过；当前继续补充普通界面汉化和缺失的提示标签。

当前稳定版为 85 条译文、123 字形，用户已确认显示正常。2026-10-25 的 IMG_4418 实测已通过主菜单七区同屏扩容验证：205 行、4,084 个不同汉字的输入与解码全部匹配，照片中七区完整可见，第 3 区宣传卡遮挡已消失。验证范围为 1920×1200、GUI 缩放 1 倍的主菜单测试；61 字字体缺口、长文本、动态内容与地图仍待处理。测试与恢复步骤见 [主菜单全量汉字测试](docs/wide-experiment.md)。实验版不是完整汉化包。

正常游戏界面测试模式当前构建包含 **1829 条汉化记录、1887 个汉字**。本轮新增 35 条外交文字修订，修正赎金支付方向、收回封臣、内阁免职、妃嫔人选与人情投票等提示。2026-10-30 已完成 239 条事件及内容修订，再补入 15 条人物/奇观上下文和脚本辅助覆盖。随后新增 19 条重复译文、模板括号与事件缺失标签修复。之后补齐 20 条决议标题/说明及两级部落马厩共用的缺失说明，并新增 56 个常规定义文件的明确引用检查；引用审计现覆盖 248 个事件文件的 38,451 处文字引用和 56 个决议文件的 1972 处文字引用，本轮再补入 13 条共用脚本提示与贷款理由，明确引用无缺失或非地图冲突。2026-11-02 已将 4 个人名/家族名罕见字加入四套 UI 字体图集和运行时度量；严格脚本字形检查现已通过，详见[字形报告](docs/script-literal-glyphs.json)。混合英文候选 172 → 135，变量差异候选 306 → 105；剩余候选的品牌、快捷键和中文语法差异已逐项记录理由，原文或译文变化后自动失效。运行 `python3 scripts/audit_localisation_coverage.py --check` 可检查新增问题，原始统计见[可复核清单](docs/localisation-quality.json)。用户于 2026 年 10 月 29 日测试的是上一版 1487 条包，反馈未发现问题；本版新增内容及多分辨率布局仍待实机验收。地图与地点名按此前约定保留英文。测试记录见 [游戏界面汉化测试](docs/gameplay-ui-test.md)，当前阶段和计划见 [当前进度与下一步计划](docs/progress.md)。

默认汉化包包含 2,994 条覆盖译文。主菜单、单人游戏大按钮及确认框标题使用 22 像素狮尾圆体 SC Bold，确认框中文正文使用 18 像素 Medium。确认框的西文标题用 VAG Bold，正文用 VAG Light。模组 ZIP 和配套 x86_64 dylib 都已随仓库提供。安装器和 Steam 启动脚本默认使用 `native/prebuilt/gameplay-ui-test/`，新电脑可免编译安装。

重建字体包时使用 `native/prebuilt/gameplay-ui-base.zip` 作为字体构建底包，并传入相应的本机字体文件。字体来源见[字体归档](third_party/fonts/README.md)，构建命令见[游戏界面汉化测试](docs/gameplay-ui-test.md#vag-确认框)。

**新电脑直接安装**

1. 在 macOS 克隆此私有仓库。仓库包含当前开发使用的第三方中文字体资源；不要把仓库改为公开。
2. 安装 Steam 版 CK2 3.3.5.1。游戏可执行文件必须与已验证版本一致，SHA-256 为 `d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f`。本包的 dylib 为 Intel `x86_64`；Apple 芯片 Mac 需通过 Rosetta 2 运行 Intel 版 CK2。
3. 在仓库根目录确认预编译文件：`(cd native/prebuilt/gameplay-ui-test && shasum -a 256 -c SHA256SUMS)`，然后安装 mod：

   ```sh
   ./scripts/install_test_mod.sh --wide-experiment --update
   ```

4. 在 Steam 的 CK2 → 属性 → 通用 → 启动选项中，填入下面一行；把仓库路径换成新电脑上的实际克隆路径：

   ```text
   "/绝对路径/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" --hook "/绝对路径/ck2-macos-chinese-patch/native/prebuilt/gameplay-ui-test/libck2_extended_hook.dylib" --site-mask 0x1fff %command%
   ```

5. 从 Steam 启动 CK2，在启动器中只启用 **CK2 Chinese UI**。基础汉化、补充汉化和界面修复包由依赖项自动加载。

这套预编译包针对上述 CK2 二进制和调用签名。构建时要求游戏 SHA-256 完全匹配；运行时还会核对主程序 UUID 和目标指令签名。不同版本可以安装 mod 文件，但 hook 会拒绝修改未支持的游戏进程并在 `/private/tmp/ck2-wide-hook.log` 记录禁用原因。需要支持新版本时，再在源码机更新偏移并重新构建、验证。第三方资源许可说明见 `third_party/ck2-chinese/README.md`。

## 目标

- 让中文文本能在 CK2 的界面、提示框和地图等位置正确显示。
- 优先支持 Steam 原生 macOS 版本。
- 覆盖 Intel Mac；在 Apple 芯片 Mac 上，通过 Rosetta 运行 Intel 版游戏时尽可能兼容。
- 尽量不分发或重新打包 CK2 的游戏文件；补丁应针对用户自己的合法安装目录工作。

Apple 芯片支持取决于 CK2 的 Intel 版能否在目标 macOS 版本的 Rosetta 环境中运行。仅提供 ARM64 补丁不会让 Intel 版 CK2 变成 ARM 原生应用。

## 当前安装目标

本机 Steam 安装目录：

```text
/Users/cen/Library/Application Support/Steam/steamapps/common/Crusader Kings II
```

此路径仅用于本地开发和验证。补丁不应默认覆盖或删除原始游戏文件；任何需要修改游戏目录的步骤都应提供备份和恢复方式。

## 技术方向

Windows 社区项目 [CK2DLL](https://github.com/matanki-saito/ck2dll) 可作为双字节字符支持和绘制行为的参考。其 Windows DLL 不能直接用于 macOS。Mac 版应先检查实际可执行文件架构、动态库依赖、文本编码和渲染调用，再决定采用原生动态库拦截、启动器辅助或版本限定的程序补丁。

在完成检查前，不预设 SDL 一定是动态链接，也不预设只替换字体或本地化文本就能完成汉化。

## 里程碑

1. 记录 CK2 版本、macOS 版本和 Mac 芯片架构。
2. 检查 Mac 游戏程序的 Mach-O 架构与动态库依赖。
3. 准备少量测试文本，验证界面、提示框和地图文字的显示路径。
4. 做出最小原型，验证中文字符、字宽、换行和字体覆盖。
5. 根据验证结果实现补丁加载、版本检查、备份与恢复流程。
6. 扩展汉化内容并在 Intel Mac 和 Apple 芯片 Mac 的 Rosetta 环境中验证。

## 暂不承诺

- 对所有 CK2 版本或所有 macOS 版本兼容。
- Apple 芯片上的 ARM 原生 CK2 支持；目前目标是 Rosetta 下运行 Intel 版游戏。
- 第三方汉化包、字体或 Windows 补丁的公开再分发权限。随私有开发仓库保存的社区包及来源说明见 `third_party/ck2-chinese/README.md`。

## 状态

已完成第一轮本机环境盘点，并新增只读检查脚本。运行方式：

```sh
./scripts/inspect_ck2.sh
./scripts/inspect_ck2.sh "/path/to/Crusader Kings II"
```

本机基线（2026-10-23）：macOS 15.6，主机架构 `x86_64`；Steam CK2 appmanifest build ID 为 `7399341`；应用可执行文件为 64 位 `x86_64` Mach-O。`Info.plist` 未提供应用版本号。可执行文件动态链接 `PDXBrowser_IPC.dylib`、`libtbb.dylib`、`libsteam_api.dylib` 和 `libpops_api.dylib`，并链接 Cocoa、OpenGL 等系统框架。由此确认目标构建是 Intel 原生程序，SDL 不在其直接动态依赖列表中。

已建立 UTF-8 简体中文词条源 `localisation/core-ui.tsv`，首批覆盖主菜单和常用操作。词条以游戏原始 key 为主键，保留英文原文用于版本核对。运行校验：

```sh
python3 scripts/validate_localisation.py
python3 scripts/validate_localisation.py --game-dir "/path/to/Crusader Kings II"
```

校验会确认 key 在目标版本中存在、英文原文一致、占位符完整且没有重复 key。默认生成不带诊断前缀的中文覆盖；需要定位加载问题时可为 `build_test_mod.py` 增加 `--marker T-`。构建及安装：

```sh
python3 scripts/build_test_mod.py --game-dir "/path/to/Crusader Kings II"
python3 scripts/build_mac_font_patch.py
python3 scripts/build_byte_glyph_test_mod.py --game-dir "/path/to/Crusader Kings II"
python3 scripts/build_font_only_test_mod.py
python3 scripts/build_font_only_test_mod.py --assets-only
python3 scripts/build_font_common_test_mod.py --game-dir "/path/to/Crusader Kings II"
python3 scripts/build_common_font_text_test_mod.py --game-dir "/path/to/Crusader Kings II"
python3 scripts/build_native_multibyte_test.py --game-dir "/path/to/Crusader Kings II"
./scripts/install_test_mod.sh --update
```

安装后，脚本会把项目中的中文包、补充包、界面修复包、字体兼容补丁及临时测试 mod 放入 CK2 用户 mod 目录；已有同名但内容不同的文件会导致安装中止，不会被覆盖。`CK2 Chinese Common Font and Text Test` 是 glyph token 基线测试；`CK2 Chinese Byte Glyph Test` 用单字节本地化编码，并将字体 ID 对齐到 MacRoman 解码后的 Unicode 值；`CK2 Chinese Native Multibyte Hook Test` 使用版本限定的 dylib 在字体绘制前解码 glyph token。后者须单独启用；这版 CK2 需由 Steam 启动，不能直接执行游戏二进制。运行 `scripts/run_ck2_multibyte_test.sh "/path/to/Crusader Kings II"` 完成 SHA-256 预检，然后将脚本输出的 wrapper 路径粘贴到 Steam Launch Options；wrapper 通过 macOS `open --env` 注入 hook，并保留 Steam 的 dyld 注入库。hook 运行记录写入 `/private/tmp/ck2-multibyte-hook.log`。正式分层测试则启用 `Chinese Language Mod for 3.x`、`CK2 Chinese Font macOS Compatibility` 和 `CK2 macOS Chinese Test`。测试覆盖从中文包读取同 key 的原生字节编码，并加上 ASCII `T-` 标记；`core-ui.tsv` 仍是本项目的翻译源。macOS 测试补丁仅覆盖 6 个字体的 `.fnt` 文件，保留 ASCII、控制字形 14/15 和主菜单测试词条所需字形；完整字库超出当前 Mac CK2 解析器限制。原始中文包保持不变。第三方素材来源和许可说明见 `third_party/ck2-chinese/README.md`。

游戏日志表明 Mac 版 CK2 不能直接解析 UTF-8 中文 CSV；测试生成器保留了中文包的原生字节编码。字体兼容补丁移除字体文件中的生成器署名行，并将字体名称元数据改成 ASCII，以适配 CK2 的位图字体解析器。当前只保留主菜单测试所需字形，并非完整游戏字库。

诊断使用独立 mod。先关闭其它 mod，只启用 `CK2 Chinese Font Assets Only Test`（仅 DDS/FNT 文件，没有 GFX 和中文文本），确认 mod archive 本身不会影响原版启动。下一步只启用 `CK2 Chinese Font Common Only Test`：构建器从目标游戏安装目录读取原版 `interface/fonts.gfx`，保留所有原版定义，只把 `common` 字体映射到 `zh-hans-16`。这样可避免最小测试文件遮掉其它原版字体定义。如果可以启动，再逐组增加字体定义，最后测试完整 `CK2 Chinese Font Only Test`。如果仍然退出，收集 `error.log`、`system.log` 和 `text.log`，继续排查这一个定义及其字体资源。待字体注册稳定后，再测试中文本地化覆盖。

如果仍在启动阶段闪退，先只启用 `Chinese Language Mod for 3.x` 和 `CK2 Chinese Font macOS Compatibility`，禁用测试覆盖，以区分字体解析与词条覆盖问题。修正编码后，`text.log` 不应再出现由 UTF-8 字节引发的 `TEXT ERROR` 标签错误。

本机字体和多字节文本诊断结果见 [`docs/macos-rendering-test.md`](docs/macos-rendering-test.md)。2026-10-24 的 v2 原生测试补上按钮的 `RenderToTexture/CString` 解码路径，以及 `vic_18/vic_22` 和 GUI 缩放字体资源映射；原有 `RenderToScreen` 路径继续保留。三项回归测试与原生内存检查已通过，真实游戏画面仍待重新启动核对；当前字体子集和单字节重映射仍只用于 11 条菜单词条测试。

可用 `./scripts/install_test_mod.sh --native-only --update` 只安装原生测试包，避免依赖其它诊断包。运行 `python3 -m unittest discover -s tests -v` 复现回归检查。当前本机游戏位于 `$HOME/Library/Application Support/Steam/steamapps/common/Crusader Kings II`，构建及启动预检时应传入此路径。

v3 修正了 v2 在 libSystem 初始化早期访问线程局部变量导致的启动崩溃。两个 interpose 入口将 TLV 访问隔离到禁止内联的处理函数，并增加主程序 UUID/范围检查。四项回归测试包含真实 dyld 注入启动及入口反汇编检查；游戏主菜单画面仍待从 Steam 启动核对。现有 Steam wrapper 启动参数可继续使用。

v4 修正后续 DLC 文件列表阶段的内存破坏：macOS 的 `memcpy/memmove` 共用被拦截的入口，现在同时保留重叠内存移动语义。五项回归测试包含双向重叠移动及文件名指针列表插入、释放检查；真实游戏启动画面仍待验证。现有启动参数和测试 mod 选择保持有效。

2026-10-25 用户实测和照片确认 v4 主菜单已正常显示中文，实际日志也记录到对应解码。当前环境为 Apple Silicon、macOS 26.5.1、Rosetta x86_64。新一轮测试覆盖扩展至 49 条菜单/设置词条及 95 个中文字形，补齐 `FE_EXIT` 和小字体；扩展版仍待实机复测。构建原生包时会直接生成匹配的字库子集，无需先更新其它字体诊断包。必须同时更新生成的 dylib 与测试 zip，不可混用旧映射。完整汉化仍需解决 123 字形容量、更多绘制路径及长文本布局。

用户随后确认退出按钮和设置界面均已显示中文。当前 v5 默认去掉 `T-` 标记，第一批游戏内汉化覆盖暂停菜单、保存/快速保存、储存并退出、返回游戏、消息设置及相关短提示，总计 71 条文本、118 个映射字形。新增 `Arial12` 字体映射以覆盖游戏内菜单的小字。七项回归测试包含无前缀译文、颜色控制码、完整字库映射及 2048 字节渲染边界；新增游戏内画面仍待实机验证。

当前单字节映射上限是 123 个字形，尚不能加载完整社区汉化包。完整事件剧情、人物、领地、外交和地图文本需要先扩展原生字形寻址和布局支持。已验证的 49 词条构建保存在本机 `native/build/verified-settings-49/`（不入 Git），用于恢复。Steam 启动参数及当前 mod 选择不变。

已开始 16 位字形扩容原型，但尚未注入游戏。原始社区包包含约 83,547 条含字形 token 的本地化记录、4,174 个不同字形；zh-hans-16.fnt 有 7,368 个字形记录。原版 CK2 的宽度计算、屏幕绘制、纹理绘制和所需尺寸路径都用输入字节直接访问 CBitmapFont 内部约 256 项的字形指针表，因此单纯增加字体文件字形不能突破限制。

独立原型位于 native/extended/，使用完整 16 位 glyph ID 二分查找、真实 BMFont 坐标与 advance、颜色控制、换行、缺字和边界错误处理。它用实际社区字形生成 512 个不同汉字的测试集合；ASan/UBSan 测试已通过，验证 7,368 个字形记录可查找。运行脚本 audit_extended_glyphs.py 和 build_extended_glyph_prototype.py，再编译 tests/native_wide_text_test.c 即可复现。

原型明确保持独立，不会替换目前已验证的 Steam hook。下一阶段需要在版本限定的 CK2 进程中把字节到字形表的访问改成扩展表，并同步修改宽度、换行、纹理和屏幕绘制路径；完成前不启用完整汉化包。

最新一批继续汉化加入了 14 条角色、消息、主菜单和存档界面词条，包括角色、消息设置、主菜单、角色姓名、存档等。当前测试包共 85 条译文，使用 123 个字形，已达到单字节兼容方案上限；继续增加中文会被构建器拒绝。下一批游戏内容必须转入 16 位字形扩容路径，当前 Native Hook 包仍保持可运行。
