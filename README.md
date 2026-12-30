# 仪表自动标注工具

`auto-annotation-tool` 是一套面向同型号仪表柜图片的本地离线标注工具。当前提供工程骨架、工作台以及可独立运行的 SIFT 图片对验证。

需要 Windows PowerShell、Python 3.11、Node.js 22.13+（22.x）或 24.x，以及 npm 10+。首次安装通常需要连接软件包仓库，安装后开发服务和本阶段页面可离线运行。

```powershell
.\scripts\setup.ps1
.\scripts\dev.ps1
```

Python 3.11 不在启动器中时，使用 `.\scripts\setup.ps1 -PythonPath 'D:\路径\python.exe'`。也可分别运行 `dev-backend.ps1` 和 `dev-frontend.ps1`。从其他目录运行时写出脚本完整路径；脚本定位项目目录并使用各自的依赖。可按本机策略启动 PowerShell，例如 `powershell -NoProfile -ExecutionPolicy Bypass -File <脚本路径>` 仅作用于该进程。

- 工作台：<http://127.0.0.1:5173/>
- API 文档：<http://127.0.0.1:8000/docs>
- 质量检查：`.\scripts\test.ps1`、`.\scripts\lint.ps1`、`.\scripts\build.ps1`
- 开发入口：[AGENTS.md](AGENTS.md) 与 [项目知识库](docs/README.md)
- 真实素材和输出放在已忽略的 `data/` 子目录。

从项目根目录运行 SIFT 自匹配（有本地真实模板时）：

```powershell
Push-Location .\backend
try {
    .\.venv\Scripts\python.exe -m app.cli match --template '..\data\templates\cabinet_001\template.jpg' --target '..\data\templates\cabinet_001\template.jpg' --debug
} finally {
    Pop-Location
}
```

匹配独立目标时将 `--target` 换成自己的图片路径。添加 `--geometry` 可用 RANSAC 验证单应矩阵；通过时 JSON 报告 `status: verified`。可在 YAML 中独立配置模板与目标的 SIFT 有效区域和排除区域（通过 `--config` 使用）。诊断为 JSON，调试图在本地 `data/debug/`。几何检查不生成标注。详见[算法说明](docs/algorithm.md)。
