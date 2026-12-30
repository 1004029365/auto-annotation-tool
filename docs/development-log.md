# 开发记录

## 人工开发：接通旋转掩膜

- 用户在 `app/core/preprocessing/masks.py` 使用 OpenCV `boxPoints` 和 `fillPoly` 实现旋转矩形填充，并修正默认 YAML 的旋转条目。
- AI 验证默认配置、SIFT 使用的掩膜及合成样本端到端输出，记录边界差异、旧测试和代码检查问题。本次只更新文档，保留手写代码和配置。详见[测试报告](test-report.md)。

## 人工开发：旋转矩形配置

- 用户手写了 `MaskRotatedRectangle`、尺寸校验及掩膜列表的联合类型，并编辑了本地工作区的默认 YAML。保留这两处人工改动。
- AI 复核了独立模型、整份 YAML 和栅格化的行为，结果同步到[算法说明](algorithm.md)与[测试报告](test-report.md)。此次仅记录现状；旋转栅格化未实现。

## SIFT 可选掩膜

- `algorithm.sift_masks` 分别配置模板、目标的有效矩形和排除矩形。图片对流程按工作图像素中心生成掩膜，SIFT 原生处理，调试图标记排除区域。
- 新增配置、缩放、双侧独立掩膜、空掩膜结果及合成斜拍误配测试。合成图对比和真实模板派生图对比在本地忽略目录；未修改原图或标注。详见[测试报告](test-report.md)。

## 第 3 阶段：RANSAC 与单应性验证

- `core/geometry/homography.py`：拟合模板→目标矩阵、排除重复端点与退化点集，并用目标原图像素复核内点。
- `core/quality/geometry.py` 和 `services/pair_geometry.py`：用内点数、比例、双方空间覆盖及投影有效性把关；失败时不输出矩阵。
- CLI 增加可选 `--geometry`；新增合成数据的几何、失败门槛及 CLI 测试。只读复核真实模板自匹配与已有派生图，未找到独立目标。实际结果见[测试报告](test-report.md)。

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
