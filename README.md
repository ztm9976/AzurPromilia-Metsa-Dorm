# 米砂 · 胧夜弥纱

让已在宿舍穿着「胧夜弥纱」的米砂，在大世界、角色页和编队页继续显示这套装扮。保留睡衣自己的骨架，由当前场景中的米砂驱动。仅作用于三维模型，头像与立绘保持原样。

[Windows 完整包](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/releases/download/v12.1.0/AzurPromilia-Metsa-Dorm-v12.1.0-windows-x64.zip) · [单独下载模组](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/releases/download/v12.1.0/atelier.metsa.retarget-0.1.0.zip) · [安装与还原](docs/使用指南.md) · [验证记录](docs/实机验证.md) · [版本记录](CHANGELOG.md)

## 基于AzurLua

1. 在 AzurLua 管理器里导入 **atelier.metsa.retarget-0.1.0.zip**，勾选「米砂 · 胧夜弥纱」。
2. 进入宿舍，让已穿这套睡衣的米砂完整出现在画面中。游戏窗口在前台时按 **F7**。
3. 回到大世界切换到米砂，模组会在模型准备好后开始跟随。按 **F8** 停止并还原。

这条路径不需要打开桌面面板，不写入跨次启动记录。想让以后每次进游戏都自动生效，请使用完整包，按[保存本机选择](docs/使用指南.md#保存本机选择)完成一次设置。

## 可选桌面面板

![米砂宿舍装扮独立面板，使用模拟数据展示自动跟随状态](docs/images/panel.png)

面板可查看当前状态、确认睡衣、启动跟随和暂停还原。关掉窗口后，游戏内跟随继续运行。自动选择按本机加载器保存，不区分账号，也不跟随后续宿舍更衣。换用其他账号前请停用模组。

## 上游项目

本项目依赖由 [horizon8964](https://github.com/horizon8964) 开发的 **AzurLua**。参见 [AzurLua 公开源码](https://github.com/CarolBcsi/AzurLua)与[0.2.14 对应提交](https://github.com/CarolBcsi/AzurLua/commit/d6a875b9e00df52b9794a15be99957c8863f4ea9)。原项目标识为 `horizon8964/AzurLua`，上面的链接指向保留原始提交的公开镜像。使用的管理器源码片段和测试引导脚本遵循 MIT 许可，详见[来源与许可](NOTICE.md)。

本项目为非官方本地工具，发布包不含游戏、模型、贴图、加载器或用户配置。请仅在获准的环境中使用有权使用的装扮，留意[上游免责声明](third_party/azurlua/DISCLAIMER.md)。

[从源码构建](docs/开发指南.md) · [查看全部测试组](tests/metsa/README.md)
