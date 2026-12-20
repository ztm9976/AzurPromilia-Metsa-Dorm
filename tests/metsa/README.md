# 米砂独立装扮离线回归测试

从仓库根目录运行。已验证的环境为 Python 3.12、Lupa 2.9 和 NumPy 2.3.5。

```sh
python -m pip install lupa==2.9 numpy==2.3.5
python -B tests/metsa/run.py
```

只跑自动启动和生命周期测试时，可指定测试组名称。名称区分大小写。

```sh
python -B tests/metsa/run.py AutoStart Lifecycle
```

每组在单独的 Python 进程中运行。任一组失败时，入口返回非零退出码。请保留 Python 断言，避免使用 `-O`。

报告位于 `build/tests/metsa/`。先看 `summary.json` 确认最近一次运行包含的测试组和通过情况，再按组名查看明细。单独运行某个组时，其他组之前的报告仍可能存在。

| 测试组 | 主要检查内容 |
| --- | --- |
| AutoStart、Lifecycle、Combined、PageHost | 自动启动、命令有效性、阶段切换、停止和清理 |
| Early、Resident、Repeat、Slow、Transfer | 首帧隐藏、资源复用、场景切换、低细节模型及超时还原 |
| Dense、MenuRoundtrip、MenuStart、Pages | 角色页、队伍页和大世界之间的切换 |
| Mapping、Render、Radial、Flex、Garment、Support | 骨骼映射、渲染对象归属、关节运动和衣物形变 |

脚本直接读取仓库里的 [米砂 Lua 模块](../../mods/atelier.metsa.retarget/)。[Lifecycle.py](Lifecycle.py) 还会校验并运行仓库附带的 [AzurLua 启动脚本](../../third_party/azurlua/bootstrap.lua)。其余输入由测试构造，包括虚拟角色、骨骼、资源句柄、命令和按键。

测试无需安装游戏或启动管理器。模拟帧数和几何计算用于检测回归。实际画面、材质表现、穿模和游戏内耗时仍需实机验证。
