# 系统 API

默认基址 `http://127.0.0.1:8000`，OpenAPI 在 `/openapi.json`，Swagger UI 在 `/docs`（页面资源默认通过 CDN 加载，完全离线时可直接查看 OpenAPI JSON）。

| 方法与路径 | 行为 |
| --- | --- |
| GET `/api/v1/health` | 进程就绪时返回 `data.status: "ok"` |
| GET `/api/v1/system/info` | 返回项目名/版本、解释器版本、OpenCV/NumPy 版本、SIFT 创建结果和环境 |

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/system/info
```

成功信封：`{"success":true,"data":{...},"error":null}`。系统数据字段为 `project_name`、`project_version`、`python_version`、`opencv_version`、`numpy_version`、`sift_available`（布尔）和 `environment`。SIFT 创建失败仍返回环境信息，状态为 false。

错误信封：`{"success":false,"data":null,"error":{"code":"NOT_FOUND","message":"Not Found"}}`。HTTP 方法与路径错误保留状态码，校验失败返回 422，未预期异常返回 500 并记录服务端日志。工作台默认请求同源 `/api/v1`；开发机 `AAT_CORS_ORIGINS` 可显式覆盖本地来源，详见后端环境示例。生产部署应通过同源代理转发 API。
