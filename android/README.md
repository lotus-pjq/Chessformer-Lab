# Chessformer Lite · Android ARM64

[返回项目首页](../README.md) · [Windows 版](../desktop/README.md)

在手机上通过 UCI 启动 Lc0，使用 T1-10Lx256D 网络做本地分析。支持点击和拖动、切换执棋方、悔棋、导入 FEN / PGN / UCI 走法以及导出 PGN。[应用清单](AndroidManifest.xml)不申请网络权限，最低 API 24，目标 API 34。

## 先验证棋规

在本目录打开终端，安装 JDK 17 后即可执行。此步无需 Android SDK、引擎或模型。

```sh
javac -encoding UTF-8 -d build/classes src/Chess.java src/Game.java src/Engine.java test/Verify.java
java -cp build/classes cn.chessformer.lite.Verify
```

预期输出 5 组 perft 节点数 `197281, 97862, 43238, 9467, 62379` 和 `Rules and PGN OK`。

## 构建本地安装包

准备 Python 3.10+、JDK 17、Android SDK Platform 35 和 Build Tools 35.0.0。以下示例在 PowerShell 中运行，`ANDROID_HOME` 应为 SDK 根目录。

1. 从 [Lc0 v0.32.1](https://github.com/LeelaChessZero/lc0/releases/tag/v0.32.1) 取得官方 Android APK，保存在本目录外并命名为 `lc0.apk`。
2. 准备 [T1-10Lx256D](https://huggingface.co/LeelaChessZero/T1-10Lx256D) 的 `t1-256x10-distilled-swa-2432500.pb.gz`。已安装桌面版时可以复用其本地文件。
3. 按实际位置调整前两行。使用常规 Python 模式运行，保留脚本中的校验断言。

```powershell
$apk = "..\..\lc0.apk"
$net = "..\desktop\weights\chessformer\t1-256x10-distilled-swa-2432500.pb.gz"
python prepare.py $apk $net
python build.py "$env:ANDROID_HOME\build-tools\35.0.0" "$env:ANDROID_HOME\platforms\android-35\android.jar" build\private build\lite.apk
```

[准备脚本](prepare.py)检查 APK 和网络摘要，提取 ARM64 ELF 并移除尾部附带的默认网络。[构建脚本](build.py)生成资源与 DEX，打包、对齐、签名并验证 APK。首次运行会在 `build/private/` 创建本地签名材料，请保留以便后续升级，切勿提交到仓库。

## 真机试走

启动后走 `e2e4`，等待电脑应手。打开「分析」查看候选箭头、搜索节点与主变化。默认使用 Eigen，若设备兼容性不佳可以切换 OpenBLAS。长时间搜索发热时可把预算调到单线程、每步 1 秒。

本仓库中的源码已验证 Java 棋规测试和 ARM64 APK 构建流程。具体设备的原生进程兼容性、速度和发热需在实机确认。

## 组件说明

应用代码沿用原工程的 [GPL v3 或更新版本](assets/COPYING.txt)。棋子设计署名 Cburnett，原生组件和模型来源见 [NOTICE](assets/NOTICE.txt)。本仓库不分发 APK、原生引擎、签名材料或 T1 权重。
