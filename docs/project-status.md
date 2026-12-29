# 项目状态

当前阶段：第 1 阶段，工程初始化。项目版本 0.1.0；下一阶段为 SIFT 核心算法验证。

已有：独立算法/诊断契约、内部标注模型、JSON 适配边界、严格的算法 YAML、FastAPI 系统 API、运行时探测 CLI、本地日志、Vue 工作台、PowerShell 脚本及项目规范。算法方法在未实现时抛出明确异常。

尚无：实际 SIFT/FLANN/Ratio Test 匹配流程、几何和质量实现、外部 JSON 转换、批处理、模板业务、SQLite 数据表、编辑器、诊断展示、桌面打包、深度学习模型。

架构依赖和数据流见 [架构](architecture.md)；最新执行证据见 [测试报告](test-report.md)，边界见 [已知问题](known-issues.md)。下一任务：先用人工构造且无敏感信息的图验证原图坐标、实际特征数、FLANN 与 Ratio Test 的诊断；获得真实标注 JSON 后再约定外部格式。
