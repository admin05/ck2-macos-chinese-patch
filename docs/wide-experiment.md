# 汉字扩容与分页测试

2026-10-25：用户照片 IMG_4413.HEIC 显示大量汉字，但标题、行号不可见且有缺行。该次启动的日志周期包含 29 条测试文本，共解码 559 字，未通过 600 字验收。当前修正版已完成自动检查，仍需从 Steam 重启游戏确认画面。

稳定版仍为用户已确认正常的 v5：85 条译文、123 字形。独立实验版保留这 85 条译文，加入 20 条人物、外交和领地短标签；并提供分页字形测试，没有启用完整汉化。

## 本次修正

- 字体文件移除 `chars count`。本机 CK2 的 `CBitmapFont::ParseFontFile` 在公共字体字段后直接期待 `char`，该计数记录会令它跳过后续全部字节字形。扩展汉字使用外部表仍可显示，但依赖原字体表的 ASCII 标题、数字和标点随之消失。修正版沿用已正常工作的 `info`、`common`、`char` 记录结构。
- 旧探针已避开 `$`、方括号、反斜杠等字符，但遗漏 `0x80`、`0xBD`，它们也是实际 `CTextFormat::ParseFromString` 的格式分隔符。当前编码同时避开这些字节和空白控制；实验包中的 85 条原译文、20 条新译文也按相同规则重新编码，真实变量和颜色指令保留。
- 日志按行输出首次收到的字节数、解码字数和内容指纹，包含解码为零的编号行；限制逐帧样本量，避免日志持续增长。检查器会拒绝缺行、字数变化和错误分页内容。

原始文本格式状态机已在隔离测试中执行：六套字体共同支持的 4,084 个不同汉字保持原字节不变，旧编码中的 `0x80`、`0xBD` 会进入格式处理分支。这不等同于实际界面绘制验收。

## 为什么不只测 600 字

600 字只用于第一轮容量与布局验证。当前社区译文共使用 4,145 个不同 CJK 汉字，其中六套字体共同支持 4,084 字，这部分分为 7 页，每页最多 600 字；前六页为 30 行 × 20 字，第七页为 484 字。每页使用不同字形，合起来覆盖六套字体共同支持的全部译文 CJK 汉字。字体表另有 7,463 个不同 ID，内部编码检查覆盖全部 ID；这两个数字的统计范围不同。

自动检查已扩大到 4,084 字 × 六字体 × 六查询路径，并执行原游戏的字宽、所需尺寸和文本格式解析指令。实机仍从第 1 页开始，确认原来的缺字与 ASCII 问题修复后，再依次测第 2—7 页。

覆盖报告 `native/build/extended-runtime/coverage.json` 明确列出未纳入七页的 61 字：其中 `亶卲嚩墯婼巿榸毾跢` 这 9 字在全部源字体中缺失，另 52 字在装饰字体中缺失。常规 14/16/18/24 号及地图字体各支持语料中的 4,136 字；装饰字体支持 4,084 字。这些缺口尚未补字，不能声称全部译文字形已通过测试。

即使全部字形页通过，长提示、事件、自动换行、颜色、图标、动态变量、不同分辨率及地图文字也需分别验证。单纯把更多汉字放到一屏不能覆盖这些行为。

## Steam 复测

1. 退出 CK2，Steam → CK2 → 属性 → 通用 → 启动选项继续使用：

   ```text
   "/Users/cen/Documents/编程/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" %command%
   ```

2. 启动器只勾选 **CK2 Chinese Wide Glyph Experiment (600)**。
3. 主菜单左侧应显示标题 `WIDE 600 / 4084 - PAGE 1/7`，下方有 `01:` 至 `30:`，每行 20 字。检查缺字、方框、重叠、裁剪，以及原有中文菜单和英文、数字。标题与行号也属于本轮验收内容。
4. 到达主菜单后运行：

   ```sh
   PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 scripts/check_wide_probe.py
   ```

   预期为 `Probe transport OK: 600 glyphs, 30 rows, page 1/7.`。它只确认最新启动收到的字节和解码结果；画面需另行检查。请保留截图和 `/private/tmp/ck2-wide-hook.log`。
5. 打开设置，再进入游戏按 Esc，检查原有中文按钮是否仍正常。

初始化日志应有：

```text
wide six glyph sites and two measurement entries installed
CK2 experimental wide hooks armed (v6, independent 16-bit table)
```

编号行应记录类似：

```text
wide probe row=01 decoded=20 bytes=64 hash=........
```

不要把正常启动、`armed`、表已加载或仅解码总数满足要求当作画面验证成功。若最后一行超出屏幕，需检查分辨率和界面缩放。

## 切换测试页

每次先退出 CK2，再构建和安装所选页。例如第 2 页：

```sh
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 scripts/build_extended_runtime.py \
  --game-dir "$HOME/Library/Application Support/Steam/steamapps/common/Crusader Kings II" \
  --probe-page 2
./scripts/install_test_mod.sh --wide-experiment --update
```

将 `2` 改为 `1` 至 `7` 即可选择对应页。Steam 启动脚本和 mod 选择不变，画面标题显示页码。每页复测后运行检查器并保存该页截图与日志；检查器依据当前构建的 manifest 比较内容，不能混用其它页的 manifest。

第 7 页应为 `WIDE 484 / 4084 - PAGE 7/7`，共 25 行，前 24 行每行 20 字，最后一行 4 字。

恢复稳定版：Steam 启动选项改回 `steam_ck2_multibyte_wrapper.sh`，只勾选 **CK2 Chinese Native Multibyte Hook Test**。

## 构建与验证

```sh
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 scripts/build_extended_runtime.py \
  --game-dir "$HOME/Library/Application Support/Steam/steamapps/common/Crusader Kings II"
./scripts/install_test_mod.sh --wide-experiment --update
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 -m unittest discover -s tests -v
```

默认输出为 Git 忽略的 `native/build/extended-runtime`。`--output` 可指定其它目录，安装器可通过 `CK2_WIDE_BUILD_DIR` 使用对应产物。构建核对本机 CK2 3.3.5.1 二进制 SHA-256，运行时再检查主映像 UUID 和八处指令签名。原游戏指令仅提取到本地构建/测试目录，不提交；磁盘上的游戏程序不修改。

检查范围包括：原游戏字宽与尺寸指令、4,084 字六字体六路径、实际文本格式状态机、全字体 ID 编码、七页内容完整且互不重复、ASCII 字体记录、变量与颜色保留、损坏日志拒绝、签名拒绝、真实 dyld 初始化与双向重叠复制，以及稳定版回归。原始指令测试使用 x86_64 进程和 ASan/UBSan。

本次完整回归共 16 项通过。

## 实现边界

扩展字形保留 `uint16_t` ID，通过外部表查询；交给游戏 FNT 解析器的 ID 仍小于 256，游戏原始指针数组不扩写。三字节旧 token 在绘制入口转为 `0x14` 和两个高位字节，使用 123 进制稠密索引，可表示 15,129 个位置，当前装载 7,463 个不同 ID。

首字节返回完整字形，两个续字节返回 advance 为 0、height 为 -1 的空记录，以跳过绘制而不被当作分隔符。寄存器桥接保留通用寄存器、标志及 XMM0–15，只替换原 MOV 的目标。

尚未接入 3D/地图文字或 `FillVertexBuffer`。外部记录不提供 kerning。完整汉化、长段落与动态内容尚未通过实机验证。
