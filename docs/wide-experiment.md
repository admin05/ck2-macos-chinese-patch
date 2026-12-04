# 主菜单全量汉字测试

2026-10-25：**IMG_4418 主菜单七区同屏扩容测试通过。** 最新真实游戏日志的七区、205 行、4,084 字全部匹配 manifest；照片中七区完整可见，第 3 区不再被 CK3 宣传卡遮挡，未见明显缺行或裁剪。此结论针对当前主菜单 14 号测试字、1920×1200、GUI 缩放 1 倍，不代表逐字像素比对或完整游戏汉化已完成。

本版通过 `interface/mainmenu_rtt.gui` 将 `rtt_browser_window` 移到屏幕外，保留窗口及其控件供游戏正常访问。此文件与 `frontend.gui` 分属不同窗口；IMG_4417 中仍遮挡第 3 区，IMG_4418 已确认位置修正生效。七区同时显示，无需翻页。

后续实际词条已进入独立的 `--mode gameplay` 构建模式，使用正常主菜单布局、536 条译文。复测人物、外交和地产界面请使用 [游戏界面汉化测试](gameplay-ui-test.md)；本页仍保留七区字形探针的构建与检查步骤。

IMG_4415.HEIC 已确认英文标题和数字行号恢复；但该次日志显示第 04 行为 0 字、第 12 行为 11 字，总计 571/600 字。两处截断恰好发生在旧编码的第一个 `~` 字节前。当前构建器已把 `~` 加入 token 载荷避让集合，保留真正的文本格式、变量与颜色指令；本次没有把旧照片记为 600 字通过。

## 直接复测

1. 退出 CK2，使用 `CK2_WIDE_BUILD_DIR="$PWD/native/build/extended-runtime" ./scripts/install_test_mod.sh --wide-experiment --update` 安装已构建的探针包。Steam 启动选项显式指定探针包的 hook：

   ```text
   "/仓库绝对路径/scripts/steam_ck2_wide_wrapper.sh" --hook "/仓库绝对路径/native/build/extended-runtime/libck2_extended_hook.dylib" %command%
   ```

2. 启动器只启用 **CK2 Chinese Wide Glyph Experiment (4084 All Groups)**。它仍使用同一个 mod 描述文件，只更新显示名称。
3. 使用当前的 **1920×1200、GUI 缩放 1 倍**。主菜单标题应为 `WIDE 4084 - ALL 7 GROUPS`，七个区块同时出现，不需要任何翻页操作。
4. 检查每区标题 `GROUP 1/7` 至 `GROUP 7/7`。前六区各 30 行、每行 20 字；第七区 25 行，前 24 行各 20 字，最后一行 4 字。合计 **205 行、4,084 个不同汉字**。行号格式为 `1.01:`、`2.01:`，最后一行为 `7.25:`。
5. 核对缺字、方框、乱码、重叠、裁剪，尤其检查 `1.04:` 与 `1.12:` 两处之前的截断位置。请保存整张主菜单截图，使七个区块均可见。
6. 到达主菜单后，在项目目录运行：

   ```sh
   PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 scripts/check_wide_probe.py
   ```

   预期输出：`Probe transport OK: 4084 glyphs, 205 rows, 7 groups.`。日志位于 `/private/tmp/ck2-wide-hook.log`。

一次运行可收集全部七区的字形输入，但需要日志与画面共同通过；仅把文本放到主菜单上，不能直接视为验收成功。小于目标分辨率或使用更高 GUI 缩放时，需要重新检查布局是否裁剪。

区块排列如下（上、下各一组）：

| 位置 | 左一列 | 左二列 | 中间 | 右一列 | 右二列 |
| --- | --- | --- | --- | --- | --- |
| 上排 | GROUP 1 | GROUP 3 | 菜单按钮 | GROUP 5 | GROUP 7 |
| 下排 | GROUP 2 | GROUP 4 | 菜单按钮 | GROUP 6 | 空余 |

每区使用同一个 300×480 的半透明深色 TGA 底板，配白色 14 号字，按 15 像素行距排列。所有文本框均有独立短本地化记录，每条最多 66 字节，避免把 4,084 字塞进同一个长字符串。字形区块位于 `frontend.gui`，遮挡它的独立 CK3 宣传窗口另通过 `mainmenu_rtt.gui` 调整。

## 验证范围

当前社区译文使用 4,145 个不同 CJK 汉字，六套字体共同支持其中 4,084 字。字体另有 7,463 个不同 ID，内部编码检查覆盖这些 ID。覆盖报告 `native/build/extended-runtime/coverage.json` 明确保留未进入本轮全量区块的 61 字：`亶卲嚩墯婼巿榸毾跢` 这 9 字在全部源字体中缺失，另外 52 字缺装饰字体。这些字尚未补入图集。

本次自动检查包括全部区块的 4,084 字完整且不重复、所有文本框在目标画面内且不重叠、原始字形宽高与文本框容量、TGA 尺寸、六套字体六条查询路径、原游戏字宽和所需尺寸指令、原始文本格式状态机、整个 CJK 范围的安全编码、真实复制 hook 的七组逐行日志及截断拒绝，以及稳定版回归。

七区版本此前完整回归共 18 项通过，宣传卡修正后的 11 项相关回归也已通过。IMG_4418 实机日志及七区可见性现已核对；对应照片、日志、manifest、覆盖报告及实际测试的 dylib/zip 已保存到忽略的 `native/build/wide-evidence/IMG_4418/`，可作为后续开发的验证基线。此前仍有遮挡的记录保存在 `native/build/wide-evidence/IMG_4417/`。

逐行日志格式为：

```text
wide probe group=1 row=01 decoded=20 bytes=66 hash=........
```

每个 `(group, row)` 首次记录一次，既不会被其它组的相同行号覆盖，也不会持续刷写每帧日志。检查器对照本次构建 manifest，拒绝缺组、缺行、字数/字节数变化、内容指纹错误和旧会话。

这些检查不能替代真实 CSV 加载及 OpenGL 绘制的完整验证。全量区块实测通过后，仍需分别验证长提示、事件、自动换行、颜色、图标、动态变量、其它分辨率与地图文字。

## 构建与恢复

默认构建全部区块：

```sh
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 scripts/build_extended_runtime.py \
  --game-dir "$HOME/Library/Application Support/Steam/steamapps/common/Crusader Kings II"
./scripts/install_test_mod.sh --wide-experiment --update
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 -m unittest discover -s tests -v
```

仅在开发者需要隔离某一区时，可加 `--probe-page 1` 至 `--probe-page 7` 构建单区诊断；正常复测无需使用此选项。默认输出为 Git 忽略的 `native/build/extended-runtime`。`--output` 可指定其它目录，安装器可通过 `CK2_WIDE_BUILD_DIR` 使用对应产物。

构建核对本机 CK2 3.3.5.1 二进制 SHA-256，运行时检查主映像 UUID 和八处指令签名。原游戏指令只提取到本地构建/测试目录，不提交。游戏内部字节表仍为 256 项，扩展字形记录通过外部表查询；续字节空记录保持 advance 0、height -1。

稳定版仍为用户已确认正常的 85 条译文、123 字形。实验包保留这 85 条译文和 20 条新短标签，没有启用完整汉化。恢复稳定版时，启动脚本改回 `steam_ck2_multibyte_wrapper.sh`，只勾选 **CK2 Chinese Native Multibyte Hook Test**。
