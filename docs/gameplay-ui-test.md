# 下一阶段：游戏界面汉化测试

> 当前条目数量、最近提交和下一步计划以 [当前进度与下一步计划](progress.md) 为准；本页保留完整的测试背景和复现说明。

## 2026-10-29：动态事件、家族关系和音乐包修订

新增 69 条核对译文，当前构建为 1487 条、1488 个汉字；内容修订源累计 113 条。52 条修复内阁职位函数、旅居教师和寻宝作用域、符文石错误的父母姓名、书籍作者与寄信人头衔等问题；17 条补全音乐包介绍、作曲者和曲目名，并纠正《阿尔比恩之歌》首行把四首写为三首的问题。

音乐说明最大行宽 400 像素、总行高 252 像素。说明框扩大到 450×252，底部 y=521，推荐栏从 y=537 开始；新增回归核对实际打包字体的 advance、每条译文的行数，以及相邻区域的几何关系。静态尺寸不等同于画面验收。原版地图字体和已有原生 hook 保留。最终完整回归 27/27 通过，1487 条打包译文、5 项校验和与隔离安装均已验证。用户测试步骤见 [当前版本测试](latest-test.md)。

混合拉丁文字候选从 186 条降至 172 条，变量差异候选从 358 条降至 306 条。候选包含品牌和正常中文语法省略，不能当作全是错误；完整索引见 [待审清单](localisation-quality.json)。

## 2026-10-29：事件正文和动态人物修订

新增 `localisation/content-review.tsv` 的 44 条核对译文，当前构建为 1418 条、1300 个汉字。32 条补齐事件、特质及宗教说明中的混合英文，修复符文石事件缺失的 `[Root.GetSonDaughter]` 左括号；12 条修正错误的人物作用域，包括内阁职位请愿、分封领地建议、教育事件及离婚说明。所有变量按原版英文逐项保留，贡赋提示的 `§W` 颜色控制也按原文保留。

审计脚本现在先解码社区汉化字形 token，再扫描已经有中文的词条；CSV 流保留 token 中可能出现的换行分隔字节，避免使用 `splitlines()` 截断字形。拉丁文字候选从 218 条降至 186 条，变量差异候选从 371 条降至 358 条。候选包括品牌、按键和翻译时有意省略的语法，不能全部视为错误；详见 [待审清单](localisation-quality.json)。地图保持原版字体，独立地图字体实验未通过画面验收，未纳入默认包。完整回归 26/26 通过；预编译包、校验和和隔离安装均已验证。实际用户目录未覆盖安装。

2026-10-26：在 IMG_4418 已通过的 4,084 字主菜单扩容基线上，正常游戏界面测试模式扩展到 **862 条自建覆盖词条**：菜单与设置 85 条、此前扩容短标签 20 条、游戏界面词条 431 条、领地与战争词条 205 条、订阅/推荐剧本/编辑器缺项 48 条、动态名称与界面语法片段 62 条、字库缺字替换 11 条。总计使用 930 个不同汉字和 947 个非 ASCII 字形，均通过四套 UI 字体的覆盖检查。2026-10-27 用户确认正常游戏界面汉化测试通过。

本轮内容以现有社区译文为基础，核对本机 CK2 3.3.5.1 的原始英文和实际 key，并调整少量术语及语序。所有实际输出以 UTF-8 TSV 的 `zh_hans` 字段为准，构建时转为安全三字节 token。2026-10-27 用户确认游戏界面测试通过；之后补入的硬编码菜单标签修复仍需随新版测试包复核。

## 2026-10-29：军队、围城与奇观界面补充

继续新增 175 条可追溯原版英文的 TSV 译文，并补充 6 个原版 GUI 中直接写入的备用开始、十字军和中华帝国标签，当前共 1374 条记录、1152 个 CJK 字形。本批覆盖部队平分、合并、重组、登船、指挥官选择、行军锁定、补员、强攻限制、劫掠，以及战争概览、地产建造、账本翻页和奇观施工操作。

奇观部分统一使用“奇观”“附属建筑”“开工费用”“每月费用”，补充工期、阶段进度、暂停与恢复、终止施工、修复与劫掠条件，以及建造历史记录。所有新增译文已核对动态变量、颜色标记和金币图标。按字体字宽检查了可静态测量的单行界面标签，均未超出原版栏宽；奇观建造说明使用四行显式换行，各行宽 240/272/192/192 像素，总行高 72 像素，适配原版 400×140 文本框。这是静态尺寸检查，动态名称、提示框展开和 GUI 缩放仍需实机复核。

构建成功，完整 24 项回归测试通过。预编译文本包、manifest 和校验和已更新，并安装到本机 CK2 用户 mod 目录。字库资源和原生 hook 字形表输入均未改变，继续使用已验证的原生 hook。

## 2026-10-29：宗教与其他常用页面补充

新增 81 条自建覆盖，当前共 1193 条记录、1128 个 CJK 字形。其中 76 条 TSV 译文覆盖宗教权威、圣地、枢机团、腐化度、宗教改革、派系、宝库、社团、共和国选举和中华帝国交互；5 条生成译文补足原版 GUI 引用但本地化表中不存在的铁人模式、贸易共和国标题及说明、枢机资助和宗教改革关闭提示。

统一了天主教与小兄弟会的枢机候选人标签，并按 110 像素栏宽缩短候选人表头。腐化度、宗教改革和进贡/敌对行动说明保留原文的动态变量、颜色和段落换行。`NO_HEAD` 同时用于宗教和共和国页面，使用通用译文“无领袖”。地图名称继续保留英文。

构建成功；完整 24 项回归测试通过。预编译文本包和 manifest 已同步更新，原生 hook 沿用已验证版本。新增页面的实际显示、长文本换行和低分辨率裁切仍需游戏内逐页复核。

## 本轮范围

- 人物查找：性别、婚姻、成年、统治者、监禁、文化、宗教、外交范围、加入宫廷等筛选。
- 人物资料：领主、年龄、继承人、家族关系、监禁、统军、教育、藏匿等状态。
- 宫廷与内阁：成员、席位、任免、投票、立场、满意与不满、工作说明。
- 地产面板：城堡、城市、神殿、贸易站、医院、堡垒、驻军、征召兵、补给等界面词条。
- 外交：婚姻与订婚、监护人、送礼、宣战、议和、领地头衔、臣服、囚犯和人情等操作标题，以及部分确认说明和提示。
- 追加界面：角色重命名、特质与外交关系提示、血脉与宝库、军队跟随与围攻、宗教转化、处决/驱逐/释放、囚犯赎金、阴谋条件、社团、游戏规则和角色/内阁/地产/军事/省份教程提示。
- 本轮新增：地图模式说明、战争名称与持续时间、战斗伤亡和士气提示、账本与军队数据栏、旧存档提示、继承法/头衔条件，以及医院和统治重心说明。另补入订阅礼物/折扣窗口、主菜单推荐剧本介绍和地图编辑控件。

862 条中包含 **224 条动态文本、39 条带换行的文本、37 条较长说明**。最长编码记录 298 字节；构建器拒绝超过 1,536 字节的原始译文，为姓名等展开保留空间。较长说明包括逮捕与暴政、宣战与停战、内阁立场、外交关系和血脉说明。

界面资源审计还找到 3 个绕过本地化表的标签：订阅列表中的 `Test` 和头衔提示中的两个拼错缺失文本标记。构建包现在覆盖对应 GUI 文件，将它们改为已有汉化 key。

字体注册在已有 common/vic_18/vic_22/arial15/Arial12 映射之外，加入 Arial12_bold、arial15bold、headline、vic_36、Mapfont 和 decorative。`decorative` 与 `decorative_color` 改用覆盖完整的 24 号中文字库，避免装饰字库缺失的 52 个社区字形显示为空；标题的装饰外观会更接近常规字体。粗体使用相同大小的常规中文字形，36 号标题使用现有 24 号字库；具体外观和行高仍需实机检查。

## 完整汉化依赖

测试 mod 依赖社区基础汉化、补充汉化和界面修复包。安装脚本会将三者一并放入 CK2 用户 mod 目录，启动器只需启用本测试 mod，依赖项会自动加载。

2026-10-29 对本机原始英语表重新审计：社区基础包覆盖 83,036 / 83,691 个有效 key，本项目额外补足 116 个，合计 83,152 / 83,691，约 **99.356%**。本项目覆盖层共 1,487 条，其中 1,433 条覆盖原版 key，54 条为生成 GUI 标签。剩余 539 个原版 key 的静态值为变量、脚本函数、数字、图标、空白或格式片段；未发现固定英文句段。另检查了 734 个英语 scripted-localisation 函数、3,795 次本地化 key 引用和 3,303 个最终输出 key，未发现未覆盖的固定英文文本叶节点。

这项统计识别中文字形 token 或本项目显式覆盖，不证明整句已完整翻译，也不衡量硬编码、动态输出、地图名称和布局。实际游戏内完成度尚未量化。完整口径、已知限制和下一步计划见 [当前进度](progress.md)，可复核数据见 [审计快照](localisation-coverage.json)。可用 `python3 scripts/audit_localisation_coverage.py --game-dir "/path/to/Crusader Kings II"` 重新审计。

有效汉化文本的字体覆盖检查通过；装饰字体别名映射到完整的 24 号中文字库。本版普通地图名称继续使用原版 `Mapfont` 并保留英文。原生地图/3D 字形路径仍有 fixture 覆盖，但不表示中文地图已经通过实机验收；其它非 `CBitmapFont` 绘字路径也仍有待验证。

## Hook 启动故障修复（2026-10-27）

原版 CK2 在清空 Steam 启动选项、关闭所有 mod 时正常启动；注入完整 hook 时退出。分组测试确认 `0x003f`、`0x00ff`、`0x03ff` 可进入主菜单，而加入地图字形查询点的 `0x07ff` 会退出。

反汇编 `CBitmapCharacterSet::FillVertexBuffer` 中偏移 `0x33785e` 的原指令为 `movq (%r13,%rax,8), %r12`。此处 `r13` 已经是 256 项字形指针表；hook 错把它当作 `CBitmapFont` 对象，在 ASCII 回退时额外加了 `0xb8`，造成无效读址。`resolve_glyph` 现在对地图站点直接从字符集表取字形，普通字体站点仍使用 `CBitmapFont` 的 `0xb8` 偏移。

修复后，掩码 `0x07ff`、`0x0fff` 和全量 `0x1fff` 均可进入主菜单。随后只启用 `CK2 Chinese UI`（依赖项自动加载）并用 `0x1fff` 启动，用户确认游戏界面汉化测试通过。完整 24 项自动化测试通过。

固定版 dylib 已更新到 `native/prebuilt/gameplay-ui-test/libck2_extended_hook.dylib`，校验和记录在同目录的 `SHA256SUMS`。使用仓库里的预编译 hook 时，可将 Steam 启动选项写为：

```text
"/仓库绝对路径/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" --hook "/仓库绝对路径/ck2-macos-chinese-patch/native/prebuilt/gameplay-ui-test/libck2_extended_hook.dylib" --site-mask 0x1fff %command%
```

## Steam 测试

1. 退出 CK2。建议显式使用仓库中的预编译 hook，避免误用较早的本机 `native/build/extended-runtime` 产物：

   ```text
   "/仓库绝对路径/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" --hook "/仓库绝对路径/ck2-macos-chinese-patch/native/prebuilt/gameplay-ui-test/libck2_extended_hook.dylib" --site-mask 0x1fff %command%
   ```

2. 启动器只启用 **CK2 Chinese UI**。它使用原实验 mod 的同一个描述文件，更新后名称会改变。
3. 主菜单应回到正常游戏布局。进入单人游戏，选角色开局或读取存档。
4. 打开人物查找，检查筛选名称和按钮；打开自己或另一角色的资料，检查年龄、关系、能力、领主和状态等文字。实际人名、头衔名和许多内容仍使用原版语言。
5. 右键点击角色头像，查看“安排婚姻”“指定监护人”“赠送礼物”“宣战”“逮捕”等外交选项。悬停查看较长说明，确认对象姓名、数值、颜色和换行正常，没有原样显示 `$NAME$` 或 `[Recipient.GetBestName]` 等模板。
6. 打开一处省份/地产面板，检查类型、驻军、征召兵和补给等文字；打开内阁，悬停能力/工作或立场说明，检查多行提示。最后按 Esc 检查原有中文菜单。

### Hook 分组诊断

先构建一份独立诊断 hook（不覆盖仓库已有的 `native/build/` 文件）：

```sh
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 scripts/build_extended_runtime.py \
  --game-dir "/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II" \
  --mode gameplay \
  --output /private/tmp/ck2-hook-diagnostic-build
```

如果 wrapper 启动失败，先关闭所有 mod，再把 Steam 启动选项改为：

```text
"/绝对路径/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" --hook "/private/tmp/ck2-hook-diagnostic-build/libck2_extended_hook.dylib" --site-mask 0 %command%
```

`--site-mask` 仅用于定位 hook 崩溃。站点掩码按 `ck2_extended_runtime.c` 中 `sites[]` 的索引选择补丁点；未提供时仍启用完整 hook。

| 掩码 | 启用内容 |
| --- | --- |
| `0` | 不改绘字指令，只保留文本复制拦截，验证 dylib 注入和复制拦截是否能启动 |
| `0x003f` | 前六个主界面字形查询点 |
| `0x00c0` | 字宽与所需尺寸计算点 |
| `0x1f00` | 其余五个绘字查询点，包括地图与 3D 路径 |
| `0x1fff` | 全部 13 个补丁点；与默认行为相同 |

先在掩码 `0` 下确认原版可启动，再依次测试 `0x003f`、`0x00ff`、`0x03ff`、`0x07ff`、`0x0fff` 和 `0x1fff`，诊断期间保持所有 mod 关闭。每一步都在前一步基础上增加绘字站点；一旦失败，可用 `0x0400` 单独确认地图站点。找到稳定组合后再测 `CK2 Chinese UI`。例如：

```text
"/绝对路径/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" --hook "/private/tmp/ck2-hook-diagnostic-build/libck2_extended_hook.dylib" --site-mask 0x003f %command%
```

请优先保留三类截图：**人物查找/资料、外交列表与长提示、地产/内阁面板**。人物状态、可用外交动作及内阁立场会随角色和 DLC 变化。

2026-10-27 实测矩阵：`0`、`0x003f`、`0x00ff`、`0x03ff` 启动通过；旧版在 `0x07ff` 失败，地图表回退修复后 `0x07ff`、`0x0fff`、`0x1fff` 均通过。只启用 `CK2 Chinese UI` 时 `0x1fff` 也通过游戏界面汉化测试。

继续审计发现主菜单 `mainmenuview.gui` 的 `Content Settings` 是硬编码按钮字串。构建器现将其改为已有本地化 key `FE_CONTENT`（社区包译为“内容管理”），并覆盖前端重复的 `FE_CONTENT_SETTINGS`、十字军准备界面、浏览器提示及两个调试按钮。更新测试包后需从 Steam 重启，确认这些界面显示中文。

角色界面教程的 `HINT_CHAR_VIEW_TEXT_1` 和 `HINT_CHAR_VIEW_TEXT_2` 也已补齐；这两段此前没有项目译文，截图中会表现为右侧英文说明与后续中文段落重叠。

## 当前进度与下一步计划

截至 2026-10-28，当前 gameplay 构建包含 1112 条汉化记录，使用 1108 个 CJK 字形。最近一轮补充了内阁、法律、科技、军事和密谋页面的标题、标签、按钮、表头、悬停提示及常见状态文字。完整回归测试 24 项全部通过，测试包已安装到本机 CK2 用户 `mod` 目录；新增页面仍需随游戏重启后逐页复核。

2026-10-28 截图问题复核：本机 `settings.txt` 为窗口模式 `1024x768`、GUI 缩放 `1.0`。原版 `hints.gui` 的提示窗从 `x=550` 开始、宽 `600`，背景会超出屏幕右边；提示正文框宽度为 225–415 像素，而引擎没有在这些文本框中可靠地按中文字符自动换行。现已根据各正文框的宽度，为 83 条提示正文加入显式换行。用户在 **1600x900** 下复测，提示窗背景完整可见，中文提示正文已正常分行，未再出现此前的右侧严重裁切。建议在图像设置中选择至少 `1280x800` 的分辨率并保持 GUI 缩放 `1.0`，以显示完整提示窗背景；新补入的家族页标签和地图名称仍需在游戏中重启后确认。

下一轮的详细顺序见 [当前进度与下一步计划](progress.md)，重点是继续扫描普通 UI 英文、逐页实机测试、审计 GUI 硬编码文本，并处理 1600x900 下的长句换行和裁切。

更新已安装的预编译测试包：

```sh
CK2_WIDE_BUILD_DIR="$PWD/native/prebuilt/gameplay-ui-test" ./scripts/install_test_mod.sh --wide-experiment --update
```

本模式没有七区字形探针；`check_wide_probe.py` 会明确提示使用本页的游戏界面检查流程。运行日志仍为 `/private/tmp/ck2-wide-hook.log`，构建 manifest 的 `mode` 为 `gameplay`，`translation_report` 记录条数、字形、动态词条和最长记录等信息。

## 构建与验证

### 新电脑免编译安装

当前已验证环境生成的预编译候选包位于 `native/prebuilt/gameplay-ui-test/`，包含 mod ZIP、描述文件、x86_64 hook、manifest 和覆盖报告。新电脑 clone 仓库后，校验并安装：

```sh
shasum -a 256 -c native/prebuilt/gameplay-ui-test/SHA256SUMS
./scripts/install_test_mod.sh --wide-experiment --update
```

Steam 启动项：

```text
"/绝对路径/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" %command%
```

替换成仓库的真实路径。启动器只选择 **CK2 Chinese UI**。必须安装与包内 SHA-256 `d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f` 完全相同的 CK2 3.3.5.1 可执行文件。dylib 为 x86_64，Apple 芯片电脑需使用 Rosetta 2。

wrapper 和安装器会先使用本机 `native/build/extended-runtime`，当它不存在时自动使用跟踪的预编译目录。源码构建要求 CK2 SHA-256 匹配；游戏运行时 hook 还会核对 UUID 和目标指令签名。其他版本可能仍打开游戏，但 hook 会拒绝修改未支持的进程，并在 `/private/tmp/ck2-wide-hook.log` 记录原因。

依赖包和预编译文件使用仓库保存的第三方中文补丁资源，仓库须保持私有。预编译包目前是待实机审核的候选，不代表 862 条自建覆盖词条已完成画面验收。

### 本机从源码构建

```sh
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 scripts/build_extended_runtime.py \
  --game-dir "$HOME/Library/Application Support/Steam/steamapps/common/Crusader Kings II" \
  --mode gameplay
./scripts/install_test_mod.sh --wide-experiment --update
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 -m unittest discover -s tests -v
```

可审阅的翻译来源：

| 文件 | 条数 | 用途 |
| --- | ---: | --- |
| `localisation/core-ui.tsv` | 85 | 已有菜单与设置 |
| `localisation/wide-ui.tsv` | 20 | 此前扩容短标签 |
| `localisation/gameplay-ui.tsv` | 433 | 人物、外交、囚犯、阴谋、军队、社团、规则和教程界面 |
| `localisation/realm-ui.tsv` | 205 | 战争、战斗、地图模式、账本、继承法和医院界面 |
| `localisation/missing-ui.tsv` | 49 | 订阅窗口、推荐剧本、地图编辑器、启动器文字和防御协定 |
| `localisation/grammar-ui.tsv` | 62 | 战争名、动态头衔、名称连接词和内容浏览标签 |
| `localisation/font-gap-ui.tsv` | 11 | 替换原字库缺失的生僻汉字 |

正常界面模式输出一份 `localisation/gameplay_ui.csv`，完整保留实际模板语法。构建检查原版英文、重复 key、所有变量及其格式修饰符（如 `$VALUE|Y%0$`）、四套常用 UI 字库的覆盖、编码往返、颜色及图标控制字节。构建会为全部 870 条文本生成已替代变量样本，并额外写入 5 个原版 GUI 未声明的浏览器/调试 key；隔离 x86_64 fixture 对受支持的 CK2 安装执行原游戏字宽和所需尺寸指令，检查四个字号下的测量及自动换行，并启用 ASan/UBSan。样本中的变量替代用于测量检查，真实变量求值和界面尺寸需以上述实机步骤验收。

设置 `CK2_GAME_DIR` 指向本机 CK2 3.3.5.1 安装后，24 项回归全部通过。检查包含原游戏字宽与文本格式代码隔离运行、所有扩容字形查询、游戏界面样本文本的布局测量、安装依赖及原生 hook 启动/重叠复制。

本轮使用独立扩容运行时，原 123 字形稳定版及 IMG_4418 的本地验证基线保留。61 字源字体缺口、事件叙事的批量汉化、地图/3D 文字及更多版面属于后续工作。

## 恢复字形探针或稳定版

重新构建七区字形探针：将构建命令中的 `--mode gameplay` 改为 `--mode probe`，再运行同一安装命令，Steam 启动脚本不变。步骤见 `docs/wide-experiment.md`。

恢复原稳定版：Steam 启动脚本改为 `steam_ck2_multibyte_wrapper.sh`，启用 **CK2 Chinese Native Multibyte Hook Test**。
