# 米砂「胧夜弥纱」v12.2.0 来源与许可

2026-12-21 发布。模组标识为 `atelier.metsa.retarget`，版本为 `12.2.0`。本版以 [ztm9976/AzurPromilia-Metsa-Dorm v12.1.0](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/tree/v12.1.0) 为基础，沿用 LAB.4 的独立骨架、膝踝补偿和衣料设置。

本版组合程序及改编代码按 [GNU Affero 通用公共许可证第 3 版](LICENSE)（AGPL-3.0-only）提供，不附带担保。第三方材料各自保留原版权与许可声明。本版的许可说明不更改已发布的 v12.1.0。

[查看本版源码](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/tree/v12.2.0) 或 [下载 AzurPromilia-Metsa-Dorm-v12.2.0-source.zip](https://github.com/ztm9976/AzurPromilia-Metsa-Dorm/releases/download/v12.2.0/AzurPromilia-Metsa-Dorm-v12.2.0-source.zip)。对应源码包括 Lua 模组、面板源文件、米砂适配规则、生成器、构建脚本和离线测试。

## AzurLua

Copyright (c) 2026 horizon8964。原项目为 [horizon8964/AzurLua](https://github.com/horizon8964/AzurLua)。本项目使用 [CarolBcsi/AzurLua 镜像中的 0.2.14 源码](https://github.com/CarolBcsi/AzurLua/commit/d6a875b9e00df52b9794a15be99957c8863f4ea9)，保留 [MIT 许可原文](third_party/azurlua/LICENSE) 和 [上游免责声明](third_party/azurlua/DISCLAIMER.md)。

换装面板的 `panel/Core.cs` 精简自 AzurLua 管理器，随附 `LICENSE-AzurLua.txt`。`third_party/azurlua/bootstrap.lua` 仅供离线测试，SHA-256 为 `4520e28a710daca12e89996acd17a62912f8c3c0a610860a618c9f8b11fbf633`。发布包不包含加载器二进制。

## Cabbird

Copyright (C) 2026 Lazarites。[Cabbird v1.6.1 的 SpecialDormOutfit 1.2.1](https://github.com/CabbirdAP/Cabbird/tree/3ec8d6183a151bec275d3daf6bace87d703713b1/plugins/SpecialDormOutfit) 采用 AGPL-3.0-only。保留 [插件原始声明](third_party/cabbird/SpecialDormOutfit/NOTICE) 和 [上游使用的 nlohmann/json 3.11.3 的 MIT 许可](third_party/cabbird/third_party/licenses/nlohmann-json-LICENSE.txt)（Copyright (c) 2013-2022 Niels Lohmann）。

2026-12-21，ztm9976/AzurPromilia-Metsa-Dorm 对上述固定版本作了以下适配。

- `world.lua` 参考 `plugin.cpp` 和 `display_retarget.hpp`，结合本机角色组件、对象引用和原皮网格识别米砂。
- `contact.lua` 将 `display_retarget.hpp` 和 `skirt_motion.hpp` 中的接触与惯性处理改写为独立骨架上的位置修正。碰撞只作用于六个裙根和五个裙摆末端，袜子保留基础跟随。
- `patchmesh.lua` 和 `gpu_read.lua` 参考 `outfit_profiles.hpp`、`mesh_partitions.hpp` 和 `readable_mesh.hpp`，使用托管数组和图形缓冲接口，按需分帧构建腰部补面。补面默认关闭。
- 生成器从 `misha-garment-motion.cbor` 和 `misha-mesh-partitions.cbor` 选取裙摆与补面规则。`misha-skin-tone.cbor` 用于离线交叉验证。裙摆碰撞和惯性常开，仅腰部补面可临时切换。

上游宿舍造型发现功能源自 Sakuya 的 [DormOutfit](https://github.com/CabbirdAP/Cabbird/tree/3ec8d6183a151bec275d3daf6bace87d703713b1/plugins/DormOutfit)。1pineappleduck 在 [PR #255](https://github.com/CabbirdAP/Cabbird/pull/255) 中贡献了动态发现和持有状态同步。本模组沿用米砂原有的穿戴确认流程。

## 游戏资料

本项目与游戏官方无隶属关系。上游贴合与分区规则源自游戏客户端资源，运行时网格由本机游戏提供。角色、装扮、商标及游戏资产的权利归各自权利人。软件许可不授予游戏资产的再分发权。
