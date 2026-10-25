# 600 汉字扩容实验版

2026-10-25：独立实验版已接入 CK2 3.3.5.1 的六处字形查询与两个测量入口。当前已通过自动检查；尚未确认 Steam 内的最终显示效果。用户此前确认正常的是 v5 的 85 条译文、123 字形版本。

本轮的目的，是验证实际游戏能否突破 123 个不同字形。测试包保留已有 85 条译文，并加入独立的 20 条人物、外交和领地标签；同时在主菜单左侧增加 `WIDE GLYPH TEST: 600` 测试区，下面排列 30 行、每行 20 个不同汉字。这些字来自已有社区译文，测试区不是连贯的游戏文案。本轮没有启用完整事件或地图汉化。

## Steam 测试

实验版使用独立动态库、mod、日志和启动脚本。当前稳定版文件已保留，安装实验版不会自动改变 Steam 启动参数或 mod 选择。

1. 退出 CK2，在 Steam → CK2 → 属性 → 通用 → 启动选项中改为：

   ```text
   "/Users/cen/Documents/编程/ck2-macos-chinese-patch/scripts/steam_ck2_wide_wrapper.sh" %command%
   ```

2. 从 Steam 启动，在启动器中只勾选 **CK2 Chinese Wide Glyph Experiment (600)**。原来的 **CK2 Chinese Native Multibyte Hook Test** 本轮取消勾选。
3. 进入主菜单，观察左侧 `WIDE GLYPH TEST: 600` 下方的 30 行汉字。确认没有方框、乱码、重叠、断字或缺行，同时检查原有中文按钮。
4. 打开设置，再进入游戏按 Esc，检查原有中文菜单及按钮是否仍正常。不要把正常启动或日志中的 `armed` 单独视为显示验证成功。

运行日志为 `/private/tmp/ck2-wide-hook.log`。初始化成功应有：

```text
wide six glyph sites and two measurement entries installed
CK2 experimental wide hooks armed (v6, independent 16-bit table)
```

各路径首次查到扩展字形会记录 `wide lookup site=...`：0/1 是按钮纹理的测量/绘制，2/3 是屏幕的测量/绘制，4 是字符串字宽，5 是所需尺寸。日志和画面要一起确认。若日志显示签名或保护权限失败，实验 hook 不启用；请提供对应日志继续定位。

恢复稳定版：启动选项中的脚本改回 `steam_ck2_multibyte_wrapper.sh`，只勾选 **CK2 Chinese Native Multibyte Hook Test**。

## 构建与验证

```sh
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 scripts/build_extended_runtime.py \
  --game-dir "$HOME/Library/Application Support/Steam/steamapps/common/Crusader Kings II"
./scripts/install_test_mod.sh --wide-experiment --update
PYTHONPYCACHEPREFIX=/private/tmp/ck2-pycache python3 -m unittest discover -s tests -v
```

默认构建目录是 `native/build/extended-runtime`，由 Git 忽略；`--output` 可指定其它目录，安装器可通过 `CK2_WIDE_BUILD_DIR` 读取对应产物。不会重建稳定版 dylib 或 zip。构建器核对本机二进制 SHA-256，运行时再核对主映像 UUID 及全部八处指令签名。游戏磁盘文件不作修改。

自动检查包括：

- 从本机合法安装提取原始 `GetWidthOfString`、`GetActualRequiredSize` 和两个 CString 方法，仅存于忽略的本地构建目录。原始指令在独立 x86_64 进程中执行，并经过与注入版相同的入口 trampoline 和汇编寄存器桥接。
- 六套字体分别计算 600 个不同汉字的总宽度和 30 行尺寸；每个汉字及其两个续字节在六处查询上下文中核对字形记录。启用 ASan/UBSan。
- 全部 7,463 个不同字体 ID 的编码往返、四种旧 token、短尾、ASCII、颜色、显式换行、错误签名无改动，以及仅安装独立实验文件。
- 真实 dyld 注入的初始化、TLS、memcpy/memmove 双向重叠回归；保留稳定版的七项检查。本轮共 11 项通过。

## 实现边界

字形身份保留为 `uint16_t`，按完整 ID 查找外部记录。原始游戏内部 256 项指针数组不扩写，交给游戏解析的 FNT 也只含小于 256 的 ID。完整坐标和 advance 保存在 dylib 的外部表，与相应 DDS 图集配套使用。

渲染入口把旧三字节 token 原地改成 `0x14` 加两个安全高位字节，保持 CString 的字节长度。两个字节使用 123 进制的稠密索引，可表示 15,129 个字形位置；本轮实际载入 7,463 个不同 ID。这里不再受 123 个单字节位置限制，但不能声称此内部编码已支持所有 65,536 个 BMP ID。

首字节查完整字形，两个续字节返回 advance 为 0、height 为 -1 的空记录。负高度让绘制跳过该记录，同时避免游戏把高度 0 识别成空格或分隔符。桥接保存通用寄存器、标志和 XMM0–15，仅改变原 MOV 指令的目标寄存器。代码页修改仅发生在进程内；全部签名通过后才安装。

目前尚未接入 3D/地图文字和 `FillVertexBuffer`。外部记录不提供 kerning。长段落的自动换行、图标、动态变量和超长屏幕文本仍需专门的实际游戏验证；实验区选择显式换行，单行 60 个文本字节，总计少于 2,048 字节。通过本轮实机测试后，再扩大实际游戏译文，先处理人物、领地和外交的短标签，然后验证长提示与事件。
