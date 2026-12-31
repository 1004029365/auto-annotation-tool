# 系统架构

```mermaid
flowchart LR
  Page["Vue 工作台"] --> Store["Pinia"]
  Store --> Axios["Axios / Vite 同源代理"]
  Axios --> API["FastAPI 系统 API"]
  API --> Probe["运行时探测"]
  CLI["Python CLI"] --> Probe
  API --> Config["校验 YAML"]
  CLI --> Config
  Python["独立 Python 调用"] --> Core["算法契约"]
  API -. 后续业务服务 .-> Core
  CLI --> Pair["图片对验证和诊断"]
  Pair --> Core
  Pair --> Debug["独立调试绘图"]
  Pair --> Mask["可选角色掩膜栅格化"]
  CLI --> PairGeometry["可选几何验证"]
  CLI --> Propagation["可选掩膜迁移及二次匹配"]
  Propagation --> PairGeometry
  Propagation --> Pair
  Propagation --> Warp["工作图二值掩膜投影"]
  PairGeometry --> Geometry["单应矩阵与几何质量"]
  PairGeometry -. 使用 .-> Core
  Adapter["JSON 适配契约"] --> Model["内部标注模型"]
  Core -. 后续使用 .-> Model
  Core -. 单独记录 .-> Diagnostics["结构化诊断"]
```

当前请求流为工作台 → Pinia → Axios → 开发代理或指定 API 基址 → FastAPI。后端在启动时读取并校验 YAML；系统接口和 CLI 共用环境探测。前端导航使用 hash，便于本地静态托管。开发 CORS 仅允许显式配置的来源。

第 2 阶段由独立图片对流程编排读取、预处理、SIFT 和 FLANN/Ratio Test；CLI 可保存调试图，核心不依赖 FastAPI。第 3 阶段由 CLI 可选调用图片对几何服务，适配匹配结果、配置和阶段诊断；独立几何模块计算单应矩阵，质量模块判断内点约束。SIFT 图像对流程按模板和目标角色将 YAML 区域栅格化为工作图掩膜；SIFT 只接收像素数组与可选掩膜，绘图继续独立。标注变换仍待后续接入。核心仅使用 Python/NumPy 和具体算法所需库；核心不读外部 JSON、不接收 Web 对象、不访问 SQLite。HTTP 与 CLI 在应用边界适配同一核心。JSON 解析器和生成器共享内部模型，匹配诊断独立于标注导出。

目录调整：保留有明确职责的算法模块；`repositories` 与 `components/annotation` 使用简短说明保留，未用到的前端 `assets`、`composables`、`utils` 暂不创建。数据目录以 `.gitkeep` 保留；samples 仅有说明；真实模板在本地忽略目录，不随仓库分发。新增共用脚本 `scripts/common.ps1` 和用于本机探测的 `app/cli.py`。

启用掩膜迁移时，由 `services/pair_propagation.py` 编排首轮验证、独立掩膜投影、可选二轮匹配及矩阵选择。核心投影模块只处理二值数组、尺寸和矩阵；匹配核心提供复用模板特征和目标工作图的入口。调试模块接收实际投影、交集及二轮点对，不重跑算法。未新增 HTTP 接口。
