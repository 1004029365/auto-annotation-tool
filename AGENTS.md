# 持续开发规范

## 开发前

1. 首先读取本文件和 [项目状态](docs/project-status.md)，按任务阅读 [架构](docs/architecture.md)、[算法](docs/algorithm.md)、[API](docs/api.md)、[数据格式](docs/data-format.md) 及适用规范。
2. 检查 `git status`、相关 `git log`、未暂存和已暂存的 `git diff`、未跟踪文件及模块源码，结合开发记录和用户说明识别来源。记录范围，保护用户已有改动及来源不明的代码。
3. 明确任务范围。优先复用人工实现，用新增模块或适配器解决兼容需求。修改人工代码前说明原因、影响和替代方案；涉及较大重构、删除模块或公共接口变化时，获得明确确认。

## 开发中

核心算法与 API、业务服务、SQLite 和前端保持解耦。遵循既定技术栈，克制依赖和抽象，不随意修改公共接口。用简明英文标识符和必要中文注释，明确坐标系、单位和数据格式。不得伪造结果或测试、删除有效测试、描述未实现功能为已实现、执行未经授权的破坏性操作。真实公司照片、标注 JSON、XML、诊断材料及敏感信息不得提交。

项目规范统一维护在 [通用开发规范](docs/coding-standards.md)、[Python](docs/python-standards.md)、[前端](docs/frontend-standards.md)、[API](docs/api-standards.md)、[测试](docs/testing-standards.md)、[Git](docs/git-standards.md)；算法诊断细则见 [算法](docs/algorithm.md)。

## 开发后

1. 执行相关自动化测试并检查代码质量；人工复查命名、职责、复杂度、重复、注释和数学可读性。
2. 同步更新受影响的架构、接口、算法和数据文档。更新 [开发记录](docs/development-log.md)、[项目状态](docs/project-status.md)、[测试报告](docs/test-report.md)；有架构调整时更新 [架构变更](docs/architecture-change-log.md)，有未解决问题时更新 [已知问题](docs/known-issues.md)。
3. 对照工作区起始状态检查范围。未经明确授权不得提交或推送，不能混入用户未完成改动；有授权时审阅暂存区，并按 Git 规范添加真实 `Author-Type`。
4. 给出本次修改、实际验证及下一步建议。确保新会话可通过本文件和文档恢复项目上下文。

## 本地业务数据

- 模板原图和原始标注放在 `data/templates/<型号>/`（例如 `template.jpg`、`template.json`）；目标照片放在 `data/targets/<型号>/`，旧有 `data/images/` 保留。路径由 CLI 参数或配置传入。
- 调试图、诊断和派生测试图写入 `data/debug/` 的独立目录；未来标注产物写入 `data/output/`，旧有 `data/outputs/` 保留。本阶段不写标注产物。
- 原始素材只读；格式或路径不符时先记录并告知，不转换、不覆盖。真实目标缺失时区分自匹配、变换派生图和独立实拍结果。
- 不提交真实图片、原始标注、调试图、派生文件或敏感诊断。运行前后用 Git 忽略规则核对；自动化测试只使用无敏感信息的人工构造样本。
