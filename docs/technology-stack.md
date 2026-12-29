# 技术栈与版本

| 层 | 已锁定版本 |
| --- | --- |
| 运行环境 | Python 3.11；Node.js 22.13+（22.x）或 24.x、npm 10+ |
| 视觉 | opencv-python-headless 4.12.0.88（cv2 报告 4.12.0）、NumPy 2.2.6 |
| 后端 | FastAPI 0.135.1、Uvicorn 0.41.0、Pydantic 2.12.5、pydantic-settings 2.13.1、PyYAML 6.0.3、标准 logging |
| 后端开发 | Pytest 8.4.2、HTTPX 0.28.1、Ruff 0.15.4 |
| 前端 | Vue 3.5.28、TypeScript 5.9.3、Vite 7.3.1、Element Plus 2.13.2、Pinia 3.0.4、Vue Router 4.6.4、Axios 1.13.6 |
| 画布与样式 | Konva 10.2.0、vue-konva 3.2.3（待首个画布接入）、Sass 1.97.3 |
| 前端质量 | ESLint 10.6.0、Prettier 3.8.1、vue-tsc 3.2.5 |

Python 的精确版本见 requirements 文件，前端直接依赖和传递依赖分别由 package.json 与 package-lock.json 固定。Node 范围满足 Vite 和插件要求，实测环境见测试报告。OpenCV 使用 headless wheel，因为图形界面由浏览器承担；4.12 wheel 在 Python 3.11 使用 NumPy 2.x（低于 2.3）。Pydantic 同时用于设置与 API/YAML 边界校验，核心使用 dataclass 与 NumPy，不引入 Web 类型。

SIFT 对尺度和旋转有适应性，FLANN 支持近邻搜索，RANSAC 排除异常对应。ORB 可在速度不足时作对照；SuperPoint + LightGlue 仅在传统方案无法满足目标时另行评估。SQLite 到业务阶段采用，本阶段不建表。Electron 不参与初始化。
