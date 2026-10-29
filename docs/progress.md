# 当前进度与下一步计划

更新时间：2026-10-29

## 当前状态

- 当前分支：`main`。最新汉化提交：`5611f9d Translate additional hardcoded gameplay UI labels`，已推送到 `origin/main`。
- 前一轮已完成并推送：宗教、派系、宝库、社团、共和国和中华帝国交互页面，以及 5 条缺失的 GUI 提示。
- 本轮新增 **181 条覆盖**，其中 175 条为可追溯原版英文的 TSV 译文，另补充 6 个原版 GUI 中直接写入的备用开始、十字军和中华帝国标签；重点覆盖部队操作限制、强攻条件，以及奇观的建造、附属建筑、工期费用、修复和历史记录。
- 当前 gameplay 构建包含 **1374 条汉化记录**，使用 **1152 个 CJK 字形**。
- 地图名称暂不汉化；已恢复原版 `Mapfont`，避免地图大面积消失。
- 已补充页面标题、标签、按钮、表头、悬停提示和常见状态文字，例如摄政、宫廷职位、继承法、科技项目、征召兵、雇佣兵、阴谋目标和囚犯等。
- 预编译文本包和 manifest 已同步更新，原生 hook 沿用已验证版本。测试包已安装到本机 CK2 用户 `mod` 目录，可用 `0x1fff` hook 启动测试。

## 整体汉化比例与统计口径

2026-10-29 对本机 CK2 原始英语本地化表重新审计，**文本 key 覆盖率为 99.356%，约 99.4%**。这是随补丁加载的社区基础汉化与本项目覆盖层合计的资源覆盖率，分母是 83,691 个有效、不重复的原版英语 key。详见 [可复核审计快照](localisation-coverage.json)。

| 指标 | 数量 | 含义 |
| --- | ---: | --- |
| 有效原版英语 key | 83,691 | 排除其它语言与参考文件，按 key 去重 |
| 社区基础包覆盖 | 83,036 | 对应译文中检测到中文字形 token |
| 本项目额外补足 | 116 | 在基础包覆盖集合之外补足的原版 key |
| 两者合计覆盖 | 83,152 | 83,036 + 116，除以 83,691 得 99.356% |
| 其余 key | 539 | 变量、脚本函数、数字、图标、空白或格式片段；未发现固定英文句段 |
| 本项目覆盖层 | 1,374 | 1,320 个原版 key 覆盖 + 54 个生成 GUI 条目 |

1,374 条覆盖不是 1,374 条全新的原版文本；其中许多是对社区已有译文的用语、语序和布局改进。54 个生成 GUI 条目不在原版英语 key 分母中，也不计入上述百分比。

**实际游戏内完成度尚不能给出可靠百分比。** 现有审计通过“含中文字形 token 或被项目显式覆盖”识别译文，不检查每一句是否翻译完整、语义准确，也不衡量动态变量最终输出、引擎硬编码、地图名称或实际布局。保留英文的地图和地点名、全部事件剧情、不同宗教/政体/DLC 功能，以及各种分辨率和 GUI 缩放，尚未完成全面实机验收。

因此，当前可对外说明为：**文本资源约 99% 已有中文覆盖；macOS 中文运行和主要界面已具备基础，当前处于界面补漏、显示兼容与实机验收阶段。** 全游戏无遗漏、无裁切的最终体验仍待验证。

## 验证结果

- 构建命令成功完成；新增译文的动态变量、颜色标记和金币图标均与原文匹配。
- 静态标签宽度检查通过；奇观建造说明已加入四行显式换行，测得最大行宽 272 像素、总行高 72 像素，适配原版 400×140 文本框。
- 最近一次完整回归测试：**24/24 通过**（对应汉化提交 `b744a92`）。本次只更新文档和审计快照，未重复运行完整原生测试。
- 本次重新执行覆盖审计；核对预编译包全部 1,368 条译文与源文件一致，5 项 SHA-256 校验通过，已安装文本包与预编译包一致。
- 测试覆盖编码、字体字形、动态变量、长文本布局、原生 hook、安装依赖和清洁 checkout。
- 当前仍需要在游戏内逐页确认新加入的普通 UI 文本，尤其是本轮军队操作和奇观施工、修复、劫掠页面的动态名称、长提示与悬停窗口。

## 已知限制

- 地图和地点名称按当前要求保留英文。
- 中文长句依赖原版界面尺寸；部分低分辨率或 GUI 缩放组合可能出现裁切，需要继续用实机截图复核。
- 动态领地名称、事件生成文本和部分运行时模板尚未作为本轮重点。
- 当前工作重点是普通 UI 英文；完整事件剧情和所有动态文本仍不在本轮范围内。

## 下一步计划

1. **优先实机验收已做内容。** 检查部队平分、合并、重组、登船、强攻与行军锁定；检查奇观建造、附属建筑、修复和劫掠。再复核宗教、派系、宝库、社团、共和国、中华帝国，以及前几轮的内阁、法律、科技、军事和密谋。每项记录英文残留、缺字、模板原样输出、裁切和重叠。
2. **检查覆盖率统计未涵盖的漏译。** 继续反查 GUI 硬编码与缺失 key；补充对“已覆盖”译文中混合英文、不完整句段的扫描，追踪运行时动态名称与脚本最终输出。现有“未覆盖 key 中无固定英文”不能替代这些检查。
3. **收敛长文本布局。** 重点检查 `1600x900` 及较低分辨率和不同 GUI 缩放下的长提示；按实际字宽调整显式换行，核对姓名、日期、数值、颜色与图标展开后的排版。
4. **扩大内容抽样。** 按宗教、政体和 DLC 功能抽查事件正文、事件选项、决议及生成文本，记录真实遗漏和翻译质量问题，再选择下一批补齐内容。地图和地点名称继续按当前要求保留英文。
5. **保持可复现交付。** 文本或代码修改后重新构建、运行合适检查及完整 24 项回归，更新预编译包、manifest、校验和与本机安装，再提交推送；仅文档记录按本次的审计与一致性检查验证。

## 复现命令

```sh
SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk \
TMPDIR=/private/tmp \
PATH=/Library/Developer/CommandLineTools/usr/bin:/usr/bin:/bin \
/usr/local/bin/python3 scripts/build_extended_runtime.py \
  --game-dir "/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II" \
  --mode gameplay \
  --output /private/tmp/ck2-gameplay-next

CK2_WIDE_BUILD_DIR=/private/tmp/ck2-gameplay-next \
./scripts/install_test_mod.sh --wide-experiment --update

CK2_GAME_DIR="/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II" \
PATH=/Library/Developer/CommandLineTools/usr/bin:/usr/bin:/bin \
SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk \
TMPDIR=/private/tmp \
/usr/local/bin/python3 -m unittest discover -s tests -v
```

覆盖率复核命令（完整统计快照见 `docs/localisation-coverage.json`）：

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/local/bin/python3 scripts/audit_localisation_coverage.py \
  --game-dir "/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II"
```
