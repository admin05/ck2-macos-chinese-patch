# CK2 中文独立整合版

`CK2 Chinese UI (Standalone)` 合并社区基础汉化、补充汉化、界面修复和本项目的 macOS 汉化。只需在启动器勾选这一项。整合时，同路径的字体和界面文件采用本项目的版本，同名词条采用本项目译文。基础包译文中的汉字会转换为 macOS 版解析器可用的字节编码，补充包脚本保留原始字节。

## 构建和本机验证

在仓库根目录运行以下命令。`--output` 可以指定另一个输出目录，`--overlay-dir` 可以指定装有模组 ZIP 和配套运行库的测试构建。

```sh
python3 scripts/build_standalone_chinese_mod.py
(cd native/build/workshop-standalone && shasum -a 256 -c SHA256SUMS)
```

1. 将输出中的 `ck2_chinese_ui_standalone.mod` 和 `ck2_chinese_ui_standalone.zip` 一起复制到 `~/Documents/Paradox Interactive/Crusader Kings II/mod/`。
2. 在 Steam 的 CK2 启动选项中填入下列命令，用输出目录的绝对路径替换 `/path/to/workshop-standalone`。运行库适用于本项目验证过的 macOS Steam 版 CK2 3.3.5.1，Apple 芯片 Mac 通过 Rosetta 2 运行。

   ```text
   "/path/to/workshop-standalone/steam_ck2_wide_wrapper.sh" --hook "/path/to/workshop-standalone/libck2_extended_hook.dylib" --site-mask 0x1fff %command%
   ```

3. 手动启动 CK2 并只勾选 **CK2 Chinese UI (Standalone)**。进入游戏后检查主菜单、人物与家族名、基础包独有的事件译文和国内界面排版。

## 工坊发布

整合版的游戏内容可作为单个工坊条目。macOS 玩家仍需安装配套运行库与脚本，并设置 Steam 启动选项。发布前需确认社区译文、字体位图等随 ZIP 分发的第三方素材许可。 [社区素材说明](../third_party/ck2-chinese/README.md) · [字体来源](../native/prebuilt/gameplay-ui-test/README.md)
