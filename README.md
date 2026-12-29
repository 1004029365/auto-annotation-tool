# 仪表自动标注工具

`auto-annotation-tool` 是一套面向同型号仪表柜图片的本地离线标注工具。本阶段提供工程骨架、算法契约和可连接真实后端的工作台。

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
