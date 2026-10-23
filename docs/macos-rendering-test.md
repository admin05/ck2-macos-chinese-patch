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
