# Chessformer Lab · Windows 工作台

[返回项目首页](../README.md) · [Android 版](../android/README.md)

## 安装与启动

在 Windows x64 上准备 Python 3.13（含 `py` 启动器）、Node.js 24 与 npm、支持 CUDA 12 的 NVIDIA 显卡和驱动，以及 `curl.exe`。在本目录打开 PowerShell。

```powershell
.\setup.ps1
.\start.bat
```

首次安装需要联网。[安装脚本](setup.ps1)创建独立虚拟环境，核验下载文件的 SHA-256，先试跑 T1，再安装其余引擎、网络和前端资源。GPU 自检失败会停止安装。日常使用直接运行 `start.bat`，浏览器会进入 [本地工作台](http://127.0.0.1:8765/)。

| 操作 | 命令 |
| --- | --- |
| 检查 Python 依赖、引擎及模型 | `.\doctor.ps1` |
| 改用另一端口 | `.\start.ps1 -Port 8766` |
| 重建前端依赖 | `.\setup.ps1 -Rebuild` |
| 结束服务 | `.\stop.bat` 或 `.\stop.bat --port 8766` |

## 实验流程

- **局面分析**　导入 FEN 或 PGN，设置引擎、MultiPV 与预算。按相同起始局面和走法序列对照候选变化。
- **引擎竞技场**　选取[开局集](openings/classic.epd)，开启换色并设置偶数局。每组开局交换双方，比单独比较白方胜率更容易看清先手影响。
- **性能评测**　修改[评测矩阵](config/benchmark.json)中的节点数、时间和重复次数。速度结果与竞技场棋力分开统计。
- **中断与恢复**　关闭浏览器后服务仍在执行。需要续跑时，先选择「完成本批后停止」，等状态变为已停止，再关闭服务。

日志、PGN、实验结果和硬件自检记录留在本地。初始模型清单为 `config/models.json`，首次安装和验证后写入忽略跟踪的 `config/models.local.json`。

## 开发验证

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:CF_ENGINE_TEST = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
cd frontend
npm run check
npm run build
```

默认运行棋规、统计和参数校验。设置环境变量后再测试引擎异常退出、搜索超时和 CUDA 搜索取消后重启，需要先安装引擎与模型。

## 依赖与来源

- [Lc0](https://github.com/LeelaChessZero/lc0)、[Stockfish](https://github.com/official-stockfish/Stockfish)、[fastchess](https://github.com/Disservin/fastchess) 的版本、许可和校验值见[引擎清单](config/engines.json)。
- T1、T512、BT3 和 BT4 使用 [Leela Chess Zero](https://huggingface.co/LeelaChessZero) 的预训练网络，具体版本见[模型清单](config/models.json)。下载和使用前请查阅各模型的上游条款。
- 棋规、PGN 与 SVG 棋子由 [python-chess](https://github.com/niklasf/python-chess) 提供，棋子设计署名 Cburnett。详见 [Python 依赖](requirements.txt) 与 [前端依赖](frontend/package.json)。
