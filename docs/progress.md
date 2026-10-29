# 当前进度与下一步计划

更新时间：2026-10-29

## 当前状态

- 当前分支：`main`。本轮继续补充军队操作、战斗与围城、战争概览、地产建造和奇观界面。
- 前一轮已完成并推送：宗教、派系、宝库、社团、共和国和中华帝国交互页面，以及 5 条缺失的 GUI 提示。
- 本轮新增 **175 条覆盖**，全部是可追溯原版英文的 TSV 译文；重点覆盖部队操作限制、强攻条件，以及奇观的建造、附属建筑、工期费用、修复和历史记录。
- 当前 gameplay 构建包含 **1368 条汉化记录**，使用 **1150 个 CJK 字形**。
- 地图名称暂不汉化；已恢复原版 `Mapfont`，避免地图大面积消失。
- 已补充页面标题、标签、按钮、表头、悬停提示和常见状态文字，例如摄政、宫廷职位、继承法、科技项目、征召兵、雇佣兵、阴谋目标和囚犯等。
- 预编译文本包和 manifest 已同步更新，原生 hook 沿用已验证版本。测试包已安装到本机 CK2 用户 `mod` 目录，可用 `0x1fff` hook 启动测试。

## 验证结果

- 构建命令成功完成；新增译文的动态变量、颜色标记和金币图标均与原文匹配。
- 静态标签宽度检查通过；奇观建造说明已加入四行显式换行，测得最大行宽 272 像素、总行高 72 像素，适配原版 400×140 文本框。
- 完整回归测试：**24/24 通过**。
- 测试覆盖编码、字体字形、动态变量、长文本布局、原生 hook、安装依赖和清洁 checkout。
- 当前仍需要在游戏内逐页确认新加入的普通 UI 文本，尤其是本轮军队操作和奇观施工、修复、劫掠页面的动态名称、长提示与悬停窗口。

## 已知限制

- 地图和地点名称按当前要求保留英文。
- 中文长句依赖原版界面尺寸；部分低分辨率或 GUI 缩放组合可能出现裁切，需要继续用实机截图复核。
- 动态领地名称、事件生成文本和部分运行时模板尚未作为本轮重点。
- 当前工作重点是普通 UI 英文；完整事件剧情和所有动态文本仍不在本轮范围内。

## 下一步计划

1. 继续扫描普通游戏界面中的英文，优先处理鼠标悬停提示、按钮、表头、状态标签和页面说明。现有覆盖审计未在未覆盖 key 中发现固定英文片段，但这不等同于实机显示全部正确。
2. 实机检查部队平分、合并、重组和登船，悬停强攻与行军锁定提示；检查奇观建造、阶段切换、附属建筑及修复/劫掠提示。继续复核前几轮页面，记录遗漏英文、裁切、重叠和未换行长句。
3. 反查 GUI 文件中的硬编码英文和未声明本地化 key，加入可验证的 TSV 条目或生成覆盖层。
4. 对较长中文提示继续调整显式换行和文本框布局，重点检查 `1600x900` 及更低分辨率。
5. 每轮修改后重新构建、运行 24 项回归测试、安装测试包，并提交推送。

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
