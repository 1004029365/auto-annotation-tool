# 初始化测试报告

验证环境：Windows 10 Pro x64（10.0.19042）、Windows PowerShell 5.1、Python 3.11.16、Node.js 24.11.1、npm 11.6.2、Microsoft Edge。系统默认 Python 为 3.13.5，本次用现有 uv 将 Python 3.11 下载到仓库忽略的 .tooling 中，未安装系统级运行时。

| 实际执行 | 结果 |
| --- | --- |
| `python -m venv backend/.venv` 与 `pip install -r backend/requirements-dev.txt` | 创建、安装成功；`pip check` 无冲突 |
| 两次 `powershell -NoProfile -ExecutionPolicy Bypass -File <项目>\scripts\setup.ps1` | 从项目外运行均通过；第二次复用 venv 和已锁定的 npm 安装 |
| 含中文与空格的副本：`setup.ps1 -PythonPath <3.11解释器>`、`test.ps1` | 全新 venv、Python/npm 安装、13 项测试和类型检查通过 |
| `scripts/test.ps1` | 13 项通过；`vue-tsc --noEmit` 通过 |
| `scripts/lint.ps1` | Ruff 检查与格式、ESLint、Prettier 均通过 |
| `scripts/build.ps1` | pip 依赖、后端导入、OpenAPI、算法配置与 Vite 构建通过，生成 `frontend/dist/` |
| `scripts/dev.ps1`，请求 `/api/v1/health` 与 `/api/v1/system/info` | 两者 HTTP 200；真实返回 Python 3.11.16、cv2 4.12.0、NumPy 2.2.6、SIFT 可用 |
| Edge 浏览器烟测（Playwright Core 控制安装好的 Edge） | 页面发出两个实际 HTTP 请求并展示版本与 SIFT 状态；占位导航正常；后端实际停止后报错且不显示旧版本；用 `dev-backend.ps1 -NoReload` 恢复并点击重试后重新连接；`dev-frontend.ps1` 单独启动已验证 |
| 运行中再次执行 `dev.ps1` | 检测到 8000 占用，退出码 1；原有服务仍可访问 |

浏览器验收临时脚本位于忽略目录 `.tooling/browser/smoke.cjs`。可用工作台、上述两个 HTTP 请求及停止/启动后端来人工复现。没有公司真实素材参与测试。

首次 Windows PowerShell 5.1 运行 setup 时，原 Python 版本检查命令的嵌套双引号被移除，已修正。早期连续执行 npm ci 遇到 EBUSY，现通过依赖清单签名复用现有安装。另有一次与浏览器烟测并行的 Pytest 启动把 venv 的 Windows 启动器当成脚本，顺序重跑通过，未确定根因。npm 报告宿主的旧用户配置警告，未修改宿主配置。实际匹配、真实 JSON 和几何精度仍待后续实现及验证。
