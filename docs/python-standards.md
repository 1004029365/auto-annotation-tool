# Python 规范

Python 3.11、PEP 8、Ruff 和 Pytest。函数/变量 snake_case、类 PascalCase、常量大写下划线。公共函数和复杂算法使用类型声明和中文 Docstring，说明用途、输入、输出、单位/坐标系和异常。图像接口还须说明颜色空间、dtype 和尺寸。

优先 pathlib、logging，合理使用 dataclass、Enum 和 Pydantic；不用 print 作应用日志。核心不可使用 FastAPI 请求或 SQLite。算法失败通过明确异常或带原因的结果报告。描述匹配、坐标转换、单应性、重投影和复杂优化时，保留有意义的中间变量及中文解释，详细理论写入算法文档。

统一运行 `scripts/lint.ps1` 与 `scripts/test.ps1`；局部可在 backend 中运行 `python -m ruff check .` 与 `python -m pytest`。
