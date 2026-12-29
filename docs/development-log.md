# 开发记录

## 第 2 阶段：SIFT 特征匹配

- `core/preprocessing/images.py`：Unicode 路径图像解码、灰度、等比缩放、可选 CLAHE 和像素恢复。
- `core/matchers/sift.py`、`pipeline.py`、`diagnostics.py`、`visualization.py`：实测 SIFT、FLANN、Ratio Test、阶段诊断及四张调试图；公共匹配接口未改。
- `app/cli.py`、`config/algorithm.yaml`：本地图片对命令与配置；实测调整 Ratio Test 到 0.65，CLAHE 保持关闭。
- 新增合成测试及 CLI、读取和失败测试，更新旧占位用例。36 项通过，统一代码检查、类型检查和前端构建通过。
- 只读核对真实模板与 JSON，派生测试产物仅保存在调试目录。缺独立业务目标；尚未做几何验证、标注迁移或 JSON 转换。同步更新 README、AGENTS 及算法、架构、格式和状态文档。

## 0.1.0 工程初始化

- backend：建立 FastAPI、算法参数校验、独立算法与 JSON 契约、CLI、运行时探测及 Pytest。
- frontend：建立 Vue 应用、真实系统探测、连接异常和重试、六个导航入口、包锁与代码质量配置。
- scripts/config/data/samples：建立 Windows 自动化、实验配置、真实数据忽略规则和样本规划。
- docs 与 AGENTS.md：记录架构、状态、阶段计划、来源标记、可读性与诊断规范。已有任务说明 annotations.md 保留在工作区。
- 验证记录与环境见 [测试报告](test-report.md)。未实施下阶段算法；待确认真实 JSON 样本、图像数据及匹配验收标准。
