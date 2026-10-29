# 当前版本测试步骤

测试包：1487 条项目覆盖译文、1488 个汉字，包含社区汉化依赖。适用于本项目已验证的 Steam macOS CK2 3.3.5.1。地图保持原版字体；目前尚不能宣称完全汉化已验收。用户已于 **2026 年 10 月 29 日** 按本页步骤测试最新版，反馈没有问题。

## 1. 退出游戏并安装当前预编译包

在本机终端运行：

```sh
cd "/Volumes/Data/编程/ck2-macos-chinese-patch"
(cd native/prebuilt/gameplay-ui-test && shasum -a 256 -c SHA256SUMS)
CK2_WIDE_BUILD_DIR="$PWD/native/prebuilt/gameplay-ui-test" \
  ./scripts/install_test_mod.sh --wide-experiment --update
```

先确认 5 项校验均为 `OK`，再安装。安装命令更新 CK2 用户目录内的生成包及描述文件；不需要重新编译。显式指定 `CK2_WIDE_BUILD_DIR` 可以确保本次测试使用仓库中的新包。

如果在另一台电脑测试，先更新该电脑的仓库，并将上述路径及下面的启动参数换成实际克隆路径。

## 2. 设置 Steam 启动参数

打开 Steam → CK2 → 属性 → 通用 → 启动选项，填入完整的一行：

```text
"/Volumes/Data/编程/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" --hook "/Volumes/Data/编程/ck2-macos-chinese-patch/native/prebuilt/gameplay-ui-test/libck2_extended_hook.dylib" --site-mask 0x1fff %command%
```

从 Steam 启动，在启动器中只勾选 **CK2 Chinese UI**，基础汉化、补充汉化和界面修复由依赖加载。使用 **1600×900、GUI 缩放 1.0** 作为这轮的基准。

## 3. 重点检查

1. **主菜单和音乐包详情**：从内容管理打开可用音乐包介绍，例如《阿尔比恩之歌》。标题、正文、曲目列表应显示中文；该包应写“四首”，不应再出现整段英文曲目。较长的《管弦领主》或维京音乐包介绍应完整分行，末尾不应覆盖下方推荐区域。
2. **读档后的常用界面**：暂停游戏，检查内阁、人物资料、外交长提示，以及军队和奇观页面。留意缺字、英文 key、重叠、裁切和原样输出的变量。
3. **新修订的事件**：遇到符文石、旅居教师、寻宝或书籍事件时，检查姓名和称呼是否属于正确人物。悼念母亲时不应显示父亲姓名；`[traveling_teacher.…]`、`[relic_hunter.…]` 等模板不应原样显示。无需专门等待这些事件才能反馈前两项结果。

## 4. 反馈问题

保留出现问题的完整游戏窗口截图；如果是提示框，再补一张包含悬停目标的截图，并说明页面或事件、分辨率和 GUI 缩放。崩溃或缺字时保留本次启动日志：

```text
/private/tmp/ck2-wide-hook.log
```

当前修订的构建、校验和、隔离安装及自动化检查不能代替上述实机画面确认。
