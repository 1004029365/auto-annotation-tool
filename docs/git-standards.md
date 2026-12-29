# Git 规范

提交采用 Conventional Commits：feat、fix、refactor、docs、test、chore。提交前检查范围、暂存区、敏感数据、测试与质量结果和文档同步。未经明确授权不得提交、推送或执行破坏性 Git 操作；不混入用户未完成修改。

正文使用独立的 `Author-Type:` 行，取值 `Human-authored`（人工主导）、`AI-generated`（AI 主导）、`AI-assisted`（协作）。这是项目自定义元数据，不是 Git 内置功能，也不是质量证明或逐行归属。按有意义的工作范围组织提交，不机械拆分，不推测未知来源，不修改人工代码的来源标记。

```text
chore: initialize auto annotation project

Author-Type: AI-generated
```

开发前读 status、相关 log、工作区及暂存 diff、未跟踪文件与相关源码，结合开发记录和用户说明识别来源；开发后对照起始状态。未提交、来源未知及明确由人工编写的代码均须保护。优先复用人工实现，新增模块或适配器；不得擅自重写、删除、改公开签名或为 AI 习惯改风格。确实需要修改时先交代原因、影响和替代方案；重大重构、删除或接口变更需用户明确确认。
