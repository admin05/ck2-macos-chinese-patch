# CK2 macOS 中文补丁

**CK2 Chinese UI for macOS** 为 Steam 版《Crusader Kings II》3.3.5.1 提供简体中文界面和游戏文本。独立整合版将社区基础汉化、补充汉化、界面修复与本项目的 macOS 适配合为一项 Mod。地图与地名目前仍以原版显示为主。[整合版说明](docs/standalone-mod.md)

## 发布状态

- **macOS 运行库 v1.0.0** 已公开，可直接下载。ZIP 内含 `x86_64` 动态库、启动脚本和校验文件。[Release 页面](https://github.com/admin05/ck2-macos-chinese-patch/releases/tag/runtime-v1.0.0) · [下载运行库 ZIP](https://github.com/admin05/ck2-macos-chinese-patch/releases/download/runtime-v1.0.0/CK2ChineseRuntime-macOS-3.3.5.1.zip)
- **独立整合版** 已验证仅启用该项 Mod 即可启动并显示中文主菜单。预编译文件位于 `native/prebuilt/standalone/`，已准备工坊上传格式，工坊订阅入口待公布。[独立整合版说明](docs/standalone-mod.md)
- 截至 2026-12-04，项目覆盖包包含 **3,036 条覆盖译文、1,941 个汉字**。这组数字统计的是 macOS 覆盖包。整合版还包含社区译文，各界面和事件的验证记录见文档。[当前测试记录](docs/latest-test.md) · [开发进度](docs/progress.md)

## 安装与启动

1. 安装 Steam macOS 版 CK2 3.3.5.1。运行库兼容已验证的 Intel `x86_64` 构建。Apple 芯片 Mac 需要 Rosetta 2。
2. 手动安装预编译版时，退出 CK2，将 `ck2_chinese_ui_standalone.mod` 和 `ck2_chinese_ui_standalone.zip` 一起复制到 `~/Documents/Paradox Interactive/Crusader Kings II/mod/`。[预编译整合版目录](native/prebuilt/standalone/)
3. 下载并解压运行库，把解压后的 `CK2ChineseRuntime` 文件夹移入 `~/Library/Application Support/`。如需核对解压文件，在该文件夹内运行 `shasum -a 256 -c SHA256SUMS`。[下载运行库 ZIP](https://github.com/admin05/ck2-macos-chinese-patch/releases/download/runtime-v1.0.0/CK2ChineseRuntime-macOS-3.3.5.1.zip)
4. 打开 Steam → 库 → Crusader Kings II → 属性 → 通用 → 启动选项。粘贴下面整行，将两处 `你的短用户名` 替换为你的 Mac 用户主目录文件夹名，保留双引号和末尾的 `%command%`。

   ```text
   "/Users/你的短用户名/Library/Application Support/CK2ChineseRuntime/steam_ck2_wide_wrapper.sh" --hook "/Users/你的短用户名/Library/Application Support/CK2ChineseRuntime/libck2_extended_hook.dylib" --site-mask 0x1fff %command%
   ```

5. 从 Steam 启动 CK2，在启动器的 Mods 页只勾选 **CK2 Chinese UI for macOS**，然后进入游戏。

运行库会检查游戏主程序的 UUID 和指令签名。已验证的游戏可执行文件 SHA-256 为 `d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f`。遇到崩溃、乱码或英文界面时，可以在反馈中附上 `/private/tmp/ck2-wide-hook.log` 和截图。

如果新版只改译文并沿用现有字库和字形映射，可以继续使用原运行库。更换配套运行库时，更新说明会列出所需版本。[字形与运行库构建说明](docs/macos-rendering-test.md)

## 资源来源与许可

仓库目前尚未发布统一的项目许可。社区译文、界面修复、字体及其生成的图集涉及各自的权利与许可。使用或再分发这些内容前，请核对对应的来源和授权。[社区汉化来源](third_party/ck2-chinese/README.md) · [字体来源](third_party/fonts/README.md) · [预编译包字体说明](native/prebuilt/gameplay-ui-test/README.md)

## 开发历史

以下保留早期测试和构建记录。独立整合版的现行构建方式见[整合版说明](docs/standalone-mod.md)。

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
