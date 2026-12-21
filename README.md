# 米砂 · 胧夜弥纱

基于 [AzurLua](https://github.com/horizon8964/AzurLua) 的独立模组。让已在宿舍穿着「胧夜弥纱」的米砂，在大世界、角色页和编队页继续显示这套装扮。睡衣保留自己的骨架，动作跟随场景里的米砂。只改变本机三维显示，头像与立绘保持原样。

[下载 Windows 完整包](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/releases/download/v12.2.0/AzurPromilia-Metsa-Dorm-v12.2.0-windows-x64.zip) · [仅下载模组](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/releases/download/v12.2.0/atelier.metsa.retarget-12.2.0.zip) · [校验值](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/releases/download/v12.2.0/SHA256SUMS.txt) · [版本记录](CHANGELOG.md)

## 安装和升级

1. 在 AzurLua 管理器里导入 **atelier.metsa.retarget-12.2.0.zip**，勾选「米砂 · 胧夜弥纱」。完整包请先解压，再导入 `mods` 目录里的 ZIP。
2. 首次使用时，进入宿舍，让已穿睡衣的米砂出现在画面中，在游戏窗口按 **F7** 确认本次跟随。回到大世界切换到米砂。按 **F8** 暂停并还原。
3. 已用 v12.1.0 保存本机选择的用户可沿用原有配置。请先阅读[升级与还原](docs/使用指南.md#升级与还原)。同时只启用一个米砂外穿版本。

两款桌面面板均可选。仅按 F7 的确认只在本次生效。要在下次启动时自动换装，请按[保存本机选择](docs/使用指南.md#保存本机选择)完成一次设置。切换账号前请停用。

## v12.2.0 衣料设置

裙摆碰撞仅修正六个裙根和五个裙摆末端。袜子沿用原有膝盖和脚踝补偿，避免额外碰撞把袜子向外撑开。腰部补面在部分姿势下会加重侧腰穿模，默认关闭。

| 游戏快捷键 | 功能 | 默认设置 |
| --- | --- | --- |
| Ctrl + F9 | 裙摆碰撞 | 开 |
| Ctrl + F10 | 腰部补面，供对照测试 | 关 |
| Ctrl + F11 | 裙摆惯性 | 开 |
| Ctrl + F12 | 关闭以上三项，保留基础睡衣 | 仅本次 |

热键只影响本次运行。用「米砂衣料对照」面板可保存整组开关，两个面板都不必常开。

| 换装和还原 | 衣料设置 |
| --- | --- |
| <img src="docs/images/panel.png" width="510" alt="换装面板，模拟自动跟随状态"> | <img src="docs/images/cloth.png" width="300" alt="衣料面板，展示默认开关"> |

## 来源与许可

感谢 [horizon8964 的 AzurLua](https://github.com/horizon8964/AzurLua)（MIT）和 [Lazarites 的 Cabbird / SpecialDormOutfit](https://github.com/CabbirdAP/Cabbird/tree/3ec8d6183a151bec275d3daf6bace87d703713b1/plugins/SpecialDormOutfit)（AGPL-3.0-only）。本版组合程序及改编代码采用 [AGPL-3.0-only](LICENSE)。第三方材料保留各自的声明和许可，详见[来源与许可](NOTICE.md)。

本项目为非官方本地工具，第三方模组存在账号风险。请仅在获准环境中使用有权使用的装扮。发布包不含游戏客户端、角色模型、贴图、加载器或个人配置。

[使用指南](docs/使用指南.md) · [验证范围与限制](docs/实机验证.md) · [从源码构建](docs/开发指南.md) · [完整对应源码](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/releases/download/v12.2.0/AzurPromilia-Metsa-Dorm-v12.2.0-source.zip) · [上游免责声明](third_party/azurlua/DISCLAIMER.md)
