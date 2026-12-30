# Chessformer Lab

在同一个国际象棋局面里，模型换了，推荐着法会变吗？搜索时间翻倍之后，第一候选还稳定吗？

Chessformer Lab 把走棋、候选变化、搜索预算和对局结果放在同一个工作台中。桌面版适合比较引擎与批量实验，Android 移植版 **Chessformer Lite** 则把棋盘、规则和本地搜索放进手机。

| | [桌面工作台](desktop/README.md) | [Android 移植版](android/README.md) |
| --- | --- | --- |
| 环境 | Windows x64、NVIDIA GPU | Android ARM64，API 24+ |
| 推理 | Lc0 CUDA、Stockfish | Lc0 CPU，Eigen / OpenBLAS |
| 用途 | MultiPV 分析、配对比赛、性能评测与棋力排行 | 离线对弈、候选箭头、棋谱导入导出 |
| 实现 | FastAPI、WebSocket、React、TypeScript | Java、原生 Android UI、独立 UCI 进程 |

## 做一次可比较的分析

1. 在桌面版「局面分析」粘贴下方 FEN，选 T1，固定节点预算和候选数，记录第一着、主变化和耗时。
2. 保持局面和历史相同，换成 BT4。先比较首选着法，再看候选顺序是否稳定。固定节点数和固定毫秒数回答的是两个不同的问题。
3. 在手机版导入同一 FEN，选择 T1 和节点预算。注意桌面分析按白方视角显示，Lite 的胜和负按搜索方显示。比较黑方局面时先统一视角。

```text
rnbqkbnr/pp2pppp/3p4/8/3NP3/8/PPP2PPP/RNBQKB1R b KQkq - 0 4
```

这是 `1.e4 c5 2.Nf3 d6 3.d4 cxd4 4.Nxd4` 后的局面，轮到黑方。若要研究重复局面，使用完整 PGN 或走法历史，单个 FEN 无法还原此前的重复次数。

## 代码入口

- [桌面棋局规则](desktop/backend/game_manager.py) · [UCI 进程管理](desktop/backend/engine_manager.py) · [竞技场](desktop/backend/tournament.py) · [排名统计](desktop/backend/elo.py)
- [交互棋盘](desktop/frontend/src/board.tsx) · [实验界面](desktop/frontend/src/research.tsx)
- [Android 棋规](android/src/Chess.java) · [移动端引擎](android/src/Engine.java) · [棋规测试](android/test/Verify.java)

本仓库提供应用源码与构建流程。引擎和预训练模型来自上游，未随仓库上传。桌面安装脚本按[引擎清单](desktop/config/engines.json)和[模型清单](desktop/config/models.json)获取依赖。手机端在构建时准备原生引擎和网络，运行时无需桌面服务。请分别查看 [桌面依赖说明](desktop/README.md#依赖与来源)和 [Lite 组件说明](android/assets/NOTICE.txt)。
