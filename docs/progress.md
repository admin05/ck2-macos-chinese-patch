# 当前进度与下一步计划

更新时间：2026-10-30

## 当前状态

完整汉化目标已按用户要求暂停；当前进度提交推送后停止开发。当前为 **1741 条项目覆盖、1875 个汉字**，依赖社区基础汉化、补充包和界面修复。用户在 2026-10-29 验收的是上一版 1487 条包；新增内容尚待实机验收。地图和地点名沿用此前约定，保留英文及原版 `Mapfont`。

上一批 `localisation/quality-review.tsv` 包含 **239 条修订**，重点包括：

- 事件人物、称谓、性别、寄信人、叛教调查对象、符文石姓名与派系目标。
- 刺客收债提示中被整句省去的参与者、债务人和动作；药水成分、中华帝国入侵目标、皇朝与书信祝语等遗漏。
- 铁匠事件的动态称谓、好感度「报告 opinion_…」占位标签，以及宗教、宝物和事件中的外文句段。
- 9 条原版遗留密谋文本中的字面 `FROM_CHARACTERNAME`，改用受支持的 `[From.GetTitledFirstName]`。这些旧文本未在当前事件脚本中找到引用；修复不代表已在运行中触发验证。

新增译文逐条核对原版来源、动态变量、重复次数和字形编码。旧姓名标记只在明确列出的 9 个 key 中归一化校验；其它 key 仍按原变量作用域及次数严格比较。新增文字全部由四套 UI 字体覆盖。

本轮在上一批基础上新增 **15 条覆盖**：6 条 `context-ui.tsv` 修订、9 条生成标签。拆分人物年龄/皇帝称谓与奇观共用的 `String_old`、`String_magnificent`，修正好客主人标签、王座说明，并补回公开改信提示中的扩展包限制。补齐演员（原版大写及脚本混合大小写引用）、七月、马奶酒和对外友好等脚本辅助 key。

预编译包内只改动 `localisation/gameplay_ui.csv`，并新增 `localisation/customizable_localisation/08_custom_loc_wonder_setup.txt` 覆盖；后者仅替换两个输出 key，原有条件、权重、顺序和行尾均保留。字体、GUI 文件及已测试的原生 dylib 沿用上一版，manifest 和 5 项校验和已同步。

新增[界面与动态文本审计](interface-localisation-audit.json)：80 个 GUI 文件、2984 处文字字段、9 个英语动态文本脚本、723 个函数、3741 处输出引用均已扫描，未发现缺失引用。修正了旧正则截断重音字符、把注释计入函数以及漏报不存在输出 key 的问题。仍有 12 组重复译文冲突保留在报告中，尚待逐项复核，不计为已解决。

## 质量复核

| 指标 | 本轮前 | 当前 |
| --- | ---: | ---: |
| 拉丁文字原始候选 | 172 | 135 |
| 变量差异原始候选 | 306 | 105 |
| 无效字形 token | 0 | 0 |
| 当前候选中未复核项 | 未区分 | 0 |

保留的 135 条拉丁文字候选为平台/品牌名、DLC 与模组术语、快捷键、扩展名和罗马数字。105 条变量差异包含正常中文主语省略、所有格省略、中性称呼、英语词尾省略及原版语法问题。逐项理由与文本指纹见 `localisation/quality-decisions.json`。原文、来源、key 或译文一旦改变，原决定失效；已修复候选留下的过期决定也会报错。

`--check` 检查新增未复核候选、过期决定、无效 token 和未覆盖固定英文。原始候选计数始终保留，不能把已复核计数当作全部文本语义正确率，也不能替代动态内容和画面验收。[审计快照](localisation-coverage.json)与[质量索引](localisation-quality.json)均可复现。

## 覆盖率口径

2026-10-30 重新审计，**原版文本 key 覆盖率仍为 99.356%**。本轮主要修订已有社区文本，因此覆盖率不会随修订条数增长。

| 指标 | 数量 |
| --- | ---: |
| 有效、不重复的原版英语 key | 83,691 |
| 社区基础包覆盖 | 83,036 |
| 本项目额外补足 | 116 |
| 合计覆盖 | 83,152 |
| 其余变量、数字、图标、空白或格式片段 key | 539 |
| 本项目原版来源 TSV 记录 | 1,678 |
| 本项目生成 GUI/脚本辅助记录（含 2 条原版演员 key） | 63 |

剩余 539 个 key 未发现固定英文句段，脚本生成文本的未覆盖叶节点也未发现固定英文。该统计不衡量引擎硬编码、所有事件分支的语义、地图名称、动态展开结果或实际布局，不能报告为「全游戏已完成 99.4% 验收」。

## 验证与限制

构建、文本与界面引用质量门禁及 5 项预编译校验通过；最终完整回归 **36/36 通过**。完整回归、隔离安装与发布记录见 [游戏界面测试记录](gameplay-ui-test.md)。新增回归检查文本复核失效、新问题不能被已有决定掩盖、旧姓名标记作用域及预编译文本与当前源一致。

本轮桌面控制工具两次启动失败，尚未取得新包的实机画面。自动化字体与布局检查不能证明所有事件窗口和缩放组合无裁切。完整汉化目标保持暂停。

## 下一步

1. 安装新版，检查长事件正文、人物姓名、称谓和悬停提示，确认没有原样变量、缺字、重叠或裁切。
2. 在 1600×900、1280×800 及不同 GUI 缩放下抽样内阁、法律、军事、宗教、社团、共和国、中华帝国和奇观页面。
3. 扩大宗教、政体、DLC、事件选项和运行时动态文本抽样，继续反查绕过本地化表的硬编码。
4. 每次新增内容后重建包、运行质量门禁和完整回归，再更新校验和并提交推送。

安装、Steam 参数和重点检查位置见 [当前版本测试步骤](latest-test.md)。

## 复现命令

```sh
export PATH=/Library/Developer/CommandLineTools/usr/bin:/usr/local/bin:/usr/bin:/bin
export SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk
export CK2_GAME_DIR="/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II"
export PYTHONDONTWRITEBYTECODE=1
# 系统盘空间不足时，使用数据盘上的项目临时目录。
mkdir -p native/build/quality-review-tmp
export TMPDIR="$PWD/native/build/quality-review-tmp"

python3 scripts/build_extended_runtime.py --game-dir "$CK2_GAME_DIR" --mode gameplay --output "$TMPDIR/package"
python3 scripts/audit_localisation_coverage.py --game-dir "$CK2_GAME_DIR" --check
python3 scripts/audit_interface_localisation.py --game-dir "$CK2_GAME_DIR" --check
python3 -m unittest discover -s tests -v
```
