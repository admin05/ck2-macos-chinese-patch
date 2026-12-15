# CK2 macOS 中文补丁

**CK2 Chinese UI for macOS** 为 Steam 版《Crusader Kings II》3.3.5.1 提供简体中文界面和游戏文本。独立整合版将社区基础汉化、补充汉化、界面修复与本项目的 macOS 适配合为一项 Mod。地图与地名目前仍以原版显示为主。[整合版说明](docs/standalone-mod.md)

## 发布状态

- **macOS 运行库 v1.0.0** 已公开，可直接下载。ZIP 内含 `x86_64` 动态库、启动脚本和校验文件。[Release 页面](https://github.com/admin05/ck2-macos-chinese-patch/releases/tag/runtime-v1.0.0) · [下载运行库 ZIP](https://github.com/admin05/ck2-macos-chinese-patch/releases/download/runtime-v1.0.0/CK2ChineseRuntime-macOS-3.3.5.1.zip)
- **独立整合版** 已在 Steam 创意工坊发布。已验证仅启用该项 Mod 即可启动并显示中文主菜单。[Steam 创意工坊订阅](https://steamcommunity.com/sharedfiles/filedetails/?id=3852782559) · [独立整合版说明](docs/standalone-mod.md)
- 截至 2026-12-04，项目覆盖包包含 **3,036 条覆盖译文、1,941 个汉字**。这组数字统计的是 macOS 覆盖包。整合版还包含社区译文，各界面和事件的验证记录见文档。[当前测试记录](docs/latest-test.md) · [开发进度](docs/progress.md)

## 安装与启动

1. 安装 Steam macOS 版 CK2 3.3.5.1。运行库兼容已验证的 Intel `x86_64` 构建。Apple 芯片 Mac 需要 Rosetta 2。
2. 在 Steam 创意工坊订阅 **CK2 Chinese UI for macOS**，或手动安装预编译版。手动安装时，退出 CK2，将 `ck2_chinese_ui_standalone.mod` 和 `ck2_chinese_ui_standalone.zip` 一起复制到 `~/Documents/Paradox Interactive/Crusader Kings II/mod/`。[Steam 创意工坊订阅](https://steamcommunity.com/sharedfiles/filedetails/?id=3852782559) · [预编译整合版目录](native/prebuilt/standalone/)
3. 下载并解压运行库，把解压后的 `CK2ChineseRuntime` 文件夹移入 `~/Library/Application Support/`。如需核对解压文件，在该文件夹内运行 `shasum -a 256 -c SHA256SUMS`。[下载运行库 ZIP](https://github.com/admin05/ck2-macos-chinese-patch/releases/download/runtime-v1.0.0/CK2ChineseRuntime-macOS-3.3.5.1.zip)
4. 打开 Steam → 库 → Crusader Kings II → 属性 → 通用 → 启动选项。粘贴下面整行，将两处 `你的短用户名` 替换为你的 Mac 用户主目录文件夹名，保留双引号和末尾的 `%command%`。

   ```text
   "/Users/你的短用户名/Library/Application Support/CK2ChineseRuntime/steam_ck2_wide_wrapper.sh" --hook "/Users/你的短用户名/Library/Application Support/CK2ChineseRuntime/libck2_extended_hook.dylib" --site-mask 0x1fff %command%
   ```

5. 从 Steam 启动 CK2，在启动器的 Mods 页只勾选 **CK2 Chinese UI for macOS**，然后进入游戏。

运行库会检查游戏主程序的 UUID 和指令签名。已验证的游戏可执行文件 SHA-256 为 `d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f`。遇到崩溃、乱码或英文界面时，可以在反馈中附上 `/private/tmp/ck2-wide-hook.log` 和截图。

如果新版只改译文并沿用现有字库和字形映射，可以继续使用原运行库。更换配套运行库时，更新说明会列出所需版本。[字形与运行库构建说明](docs/macos-rendering-test.md)

## 资源来源与许可

本项目有权授权的原创 macOS 运行库代码和 Steam 启动脚本采用 **PolyForm Noncommercial 1.0.0**。该许可适用于 `native/ck2_multibyte_hook.c`、`native/extended/` 下的 `ck2_extended_runtime.c`、`ck2_extended_runtime.h` 和 `ck2_extended_bridge.S`，以及 `scripts/steam_ck2_wide_wrapper.sh` 及其随运行库分发的副本。按许可条款可为非商业目的使用、修改和分发这些内容。商业使用须另行取得权利人的授权。[PolyForm Noncommercial 1.0.0 许可全文](https://polyformproject.org/licenses/noncommercial/1.0.0/)

社区基础汉化、补充汉化、界面修复、第三方字体及其生成的图集，按各自权利人的授权处理。使用或再分发前，请查阅对应的来源和许可。[社区汉化来源](third_party/ck2-chinese/README.md) · [字体来源](third_party/fonts/README.md) · [预编译包字体说明](native/prebuilt/gameplay-ui-test/README.md)
