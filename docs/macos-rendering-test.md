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

单字节探针仍显示拉丁/标点字形。测试 CSV 的首个词条字节 `85 80 8D 8B` 按 MacRoman 对应 U+00D6、U+00C4、U+00E7、U+00E3；截图结果与游戏按 MacRoman 解码相符。初版探针把字体记录重映射到原始字节 ID，和游戏实际查找的 Unicode ID 不一致。现已调整 `CK2 Chinese Byte Glyph Test`，将 21 个汉字字形挂到对应 MacRoman Unicode ID，并更新用户 mod 目录中的 ZIP。需要再单独启动验证；若仍乱码，再进入 macOS 原生文本绘制 hook 原型阶段。
